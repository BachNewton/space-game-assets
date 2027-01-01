"""Measures the mouth of every engine nozzle of every starship and shuttlecraft, and writes engines.json.

    python effects/measure_engines.py

Rays go outward from each Main_nn marker, a little inside the nozzle, until they meet its wall. Run it again after an engine changes."""
import json
import os
import struct

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KIND = {5120: "i1", 5121: "u1", 5122: "i2", 5123: "u2", 5125: "u4", 5126: "f4"}
WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
RAYS = 48


def load(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    return json.loads(b[20:20 + n]), b[28 + n:]


def read(j, data, i):
    a = j["accessors"][i]
    v = j["bufferViews"][a["bufferView"]]
    t, w = np.dtype("<" + KIND[a["componentType"]]), WIDE[a["type"]]
    at, step = v.get("byteOffset", 0) + a.get("byteOffset", 0), v.get("byteStride") or t.itemsize * w
    raw = np.lib.stride_tricks.as_strided(np.frombuffer(data, np.uint8, offset=at), (a["count"], t.itemsize * w), (step, 1))
    out = np.ascontiguousarray(raw).view(t).reshape(-1, w).astype(np.float64)
    return out / np.iinfo(t).max if a.get("normalized") else out


def local(n):
    if "matrix" in n:
        return np.array(n["matrix"]).reshape(4, 4).T
    x, y, z, w = n.get("rotation", (0, 0, 0, 1))
    r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    m = np.eye(4)
    m[:3, :3] = r * np.array(n.get("scale", (1, 1, 1)))
    m[:3, 3] = n.get("translation", (0, 0, 0))
    return m


def nozzles(path):
    j, data = load(path)
    marks, tris = {}, []

    def walk(i, m):
        n = j["nodes"][i]
        name = n.get("name", "")
        if name.startswith(("Collision", "Trigger")):
            return
        m = m @ local(n)
        if name.startswith("Main_"):
            marks[name] = m
        if "mesh" in n:
            for p in j["meshes"][n["mesh"]]["primitives"]:
                v = read(j, data, p["attributes"]["POSITION"]) @ m[:3, :3].T + m[:3, 3]
                k = read(j, data, p["indices"]).astype(int).ravel() if "indices" in p else np.arange(len(v))
                tris.append(v[k].reshape(-1, 3, 3))
        for c in n.get("children", ()):
            walk(c, m)
    for r in j["scenes"][j.get("scene", 0)]["nodes"]:
        walk(r, np.eye(4))
    tris = np.concatenate(tris)
    lo, hi = tris.min(1), tris.max(1)
    places = {k: m[:3, 3] for k, m in marks.items()}
    out = []
    for name, m in sorted(marks.items()):
        p, d = m[:3, 3], m[:3, 2] / np.linalg.norm(m[:3, 2])
        gap = min([np.linalg.norm(q - p) for k, q in places.items() if k != name] + [30])
        u = np.cross((0, 1, 0), d)
        u /= np.linalg.norm(u)
        v = np.cross(d, u)
        near = tris[((hi > p - gap * 1.5) & (lo < p + gap * 1.5)).all(1)]
        a = np.arange(RAYS) / RAYS * 2 * np.pi
        ray = np.cos(a)[:, None] * u + np.sin(a)[:, None] * v
        best = None
        for depth in np.concatenate([[.01, .03], np.linspace(.06, 1.2, 20)]) * min(gap * .5, 6):
            o = p - d * depth
            s = (near - o) @ d
            cut = near[(s.min(1) < 0) & (s.max(1) > 0)]
            if not len(cut):
                continue
            e1, e2, q = cut[:, 1] - cut[:, 0], cut[:, 2] - cut[:, 0], o - cut[:, 0]
            far = np.full(RAYS, np.inf)
            for i, r in enumerate(ray):
                h = np.cross(r, e2)
                det = (e1 * h).sum(1)
                ok = np.abs(det) > 1e-12
                f = np.where(ok, 1 / np.where(ok, det, 1), 0)
                x = f * (q * h).sum(1)
                w = np.cross(q, e1)
                y, t = f * (w @ r), f * (e2 * w).sum(1)
                t = t[ok & (x >= 0) & (y >= 0) & (x + y <= 1) & (t > 1e-4)]
                if len(t):
                    far[i] = t.min()
            hit = np.isfinite(far) & (far < gap)
            if hit.mean() > .9 and np.median(far[hit]) > .04 * min(gap, 6):
                best = (depth, np.where(hit, far, np.nan))
                break
        if not best:
            out.append(dict(marker=name, shape="none", at=p, d=d, gap=gap))
            continue
        far = best[1]
        w, h = np.nanmax(np.abs(np.cos(a)) * far), np.nanmax(np.abs(np.sin(a)) * far)
        corner = np.nanmean(far[RAYS // 8::RAYS // 4]) / np.hypot(w, h)            # round .71, octagon about .8, square 1
        out.append(dict(marker=name, shape="round" if corner < .74 and abs(w - h) < .1 * w else "box", at=p, d=d, half=(w, h), corner=corner, depth=best[0]))
    return out


# Mouths that a ray cannot find, because louvers or a grating close them: half width and half height in meters, read from the model
CLOSED = {"brannoc_ship": {"Main_01": (4.0, 6.5), "Main_02": (5.5, 8.4), "Main_03": (4.0, 6.5)},
          "pellin_ship": {**{f"Main_{i:02d}": (.55, .4) for i in (5, 6, 7)}, **{f"Main_{i:02d}": (.35, .85) for i in (8, 9, 10, 11)}},
          "joined_ship": {f"Main_{i:02d}": (27.9, 27.9) for i in range(1, 7)}}


def bank(ns):
    """Many equal nozzles in a full, regular grid are drawn as one exhaust with cells."""
    at = np.array([n["at"] for n in ns])
    x, y = np.unique(np.round(at[:, 0], 1)), np.unique(np.round(at[:, 1], 1))
    if len(ns) < 9 or len(x) * len(y) != len(ns):
        return None
    step = np.array([x[1] - x[0], y[1] - y[0]])
    return dict(markers=[n["marker"] for n in ns], at=at.mean(0), half=step * (len(x), len(y)) / 2, cells=[len(x), len(y)], fill=ns[0]["half"][0] * 2 / step[0])


if __name__ == "__main__":
    c = json.load(open(os.path.join(ROOT, "catalog", "catalog.json"), encoding="utf-8"))["entries"]
    look = json.load(open(os.path.join(HERE, "cultures.json"), encoding="utf-8"))["cultures"]
    craft, r = {}, lambda v: [round(float(a), 2) for a in v]
    for k, e in sorted(c.items()):
        if e["kind"] not in ("starship", "shuttlecraft"):
            continue
        ns = nozzles(os.path.join(ROOT, e["files"]["model"]))
        for n in ns:
            if n["marker"] in CLOSED.get(k, {}):
                n["half"], n["shape"] = CLOSED[k][n["marker"]], "round" if k == "joined_ship" else "box"
            if "half" not in n:
                raise SystemExit(f"{k} {n['marker']}: no nozzle wall found. Give its size in CLOSED")
        b = bank(ns)
        cells = look[e["culture"]]["engine"].get("cells_per_m", 0)
        craft[k] = dict(model=e["files"]["model"], exhausts=[dict(markers=b["markers"], shape="box", at=r(b["at"]), half=r(b["half"]), cells=b["cells"], fill=round(b["fill"], 2))] if b else
                        [dict(markers=[n["marker"]], shape=n["shape"], half=r(n["half"]), **({"cells": [max(4, round(2 * h * cells)) for h in n["half"]], "fill": .6} if cells else {})) for n in ns])
        print(k, len(ns), "nozzles,", len(craft[k]["exhausts"]), "exhausts", flush=True)
    about = "Built by effects/measure_engines.py. One entry for each exhaust: the markers it covers, and half the width and height of its mouth in meters. 'at' only where one exhaust covers several markers. 'cells' is a grid of small jets, 'fill' the open share of each cell."
    lines = ",\n".join(f'  "{k}": {{"model": {json.dumps(v["model"])}, "exhausts": [\n' + ",\n".join("    " + json.dumps(x) for x in v["exhausts"]) + "]}" for k, v in craft.items())
    with open(os.path.join(HERE, "engines.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(f'{{"about": {json.dumps(about)},\n "craft": {{\n{lines}}}}}\n')
