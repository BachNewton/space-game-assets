"""Checks how weapons, scanners and tools are held:  python tools/grips.py [file or folder ...]     (default: every published model)

Grip_Main and Grip_Off are where the hands close, in the same frame as Hand_R and Hand_L on people (universe-guide.md, section 10): +Y along the handle toward the thumb, +Z out
past the knuckles. In glTF axes, where an item's front is +Z and its top +Y, that leaves two ways to hold something in the main hand:

  upright   a handle that stands up, as on a pistol, a scanner or a slate: knuckles to the front
  along     a handle that runs front to back, as on a sword, a staff or a torch: thumb to the front

Every weapon, scanner and mining tool is checked, and whatever else has a Tip, a Muzzle or a Sensor. Goods, crates and coins use the same frame, but are picked up from any side. Measured with everything unfolded, as the clips that open the item leave it:
  - the handle really runs along +Y: of all directions, the piece in the fist is thinnest about its own axis
  - Grip_Main is upright or along, never backward
  - the tip of a weapon to strike with is on the thumb's side, or straight ahead of the knuckles
"""
import json
import os
import re
import struct
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from clips import HELD  # noqa: E402
from interface import ROOT, published  # noqa: E402
from ports import TYPES, UNSEEN, matrix  # noqa: E402

OPENS = re.compile(r"Deploy|Unpack|Unfold|Extend")
NEAR, SLAB, HANDLE, LEAN = .060, .025, .032, 35                                  # meters, meters, meters from the axis, degrees
WAYS = np.random.default_rng(3).normal(size=(600, 3))
WAYS /= np.linalg.norm(WAYS, axis=1, keepdims=True)


def reach(points, axis):
    """How far the piece in the fist reaches from an axis."""
    h = points @ axis
    m = np.abs(h) < SLAB
    return np.percentile(np.linalg.norm(points[m] - h[m, None] * axis, axis=1), 90) if m.sum() > 20 else 9.0


def check(f):
    with open(os.path.join(ROOT, f), "rb") as h:
        blob = h.read()
    size = struct.unpack("<I", blob[12:16])[0]
    if b"Grip_Main" not in blob[20:20 + size]:
        return None
    j, data = json.loads(blob[20:20 + size]), memoryview(blob)[28 + size:]
    nodes = [dict(n) for n in j["nodes"]]

    def values(i):
        a, v = j["accessors"][i], j["bufferViews"][j["accessors"][i]["bufferView"]]
        t, k = np.dtype(TYPES[a["componentType"]]), {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        at, step = v.get("byteOffset", 0) + a.get("byteOffset", 0), v.get("byteStride", 0) or t.itemsize * k
        return np.ndarray((a["count"], k), t, data, at, (step, t.itemsize)).astype(np.int64 if k == 1 and t.kind == "u" else float)

    for a in j.get("animations", []):
        for c in a["channels"] if OPENS.search(a["name"]) else []:
            if c["target"]["path"] in ("translation", "rotation", "scale"):
                nodes[c["target"]["node"]][c["target"]["path"]] = values(a["samplers"][c["sampler"]]["output"])[-1].tolist()
    world = {}

    def place(i, m):
        world[i] = m @ matrix(nodes[i])
        for k in nodes[i].get("children", []):
            place(k, world[i])

    for i in j["scenes"][j.get("scene", 0)]["nodes"]:
        place(i, np.eye(4))
    faces = []
    for i, m in world.items():
        if "mesh" in nodes[i] and not UNSEEN.match(nodes[i].get("name", "")):
            for p in j["meshes"][nodes[i]["mesh"]]["primitives"]:
                v = values(p["attributes"]["POSITION"])[:, :3] @ m[:3, :3].T + m[:3, 3]
                faces.append(v[values(p["indices"])[:, 0].reshape(-1, 3)] if "indices" in p else v.reshape(-1, 3, 3))
    at = {nodes[i].get("name"): m for i, m in world.items()}
    if not {"Tip", "Muzzle", "Sensor"} & set(at) and os.path.basename(f)[:-4] not in HELD:
        return None
    faces = np.concatenate(faces)
    bad = []
    for name in ("Grip_Main", "Grip_Off"):
        if name not in at:
            continue
        spot, axes = at[name][:3, 3], at[name][:3, :3] / np.linalg.norm(at[name][:3, :3], axis=0)
        thumb, knuckles = axes[:, 1], axes[:, 2]
        if name == "Grip_Main" and not (knuckles[2] > .7 and thumb[1] > -.3 or thumb[2] > .7):
            bad.append(f"{name} faces wrong: thumb {np.round(thumb, 2).tolist()}, knuckles {np.round(knuckles, 2).tolist()}")
        close = faces[(faces.min(1) < spot + NEAR).all(1) & (faces.max(1) > spot - NEAR).all(1)] - spot
        area = np.linalg.norm(np.cross(close[:, 1] - close[:, 0], close[:, 2] - close[:, 0]), axis=1)
        if not len(close) or not area.sum():
            bad.append(f"{name} has nothing to hold")
            continue
        rng = np.random.default_rng(0)
        t, u = close[rng.choice(len(close), 20000, p=area / area.sum())], rng.random((20000, 2))
        u = np.where(u.sum(1, keepdims=True) > 1, 1 - u, u)
        points = t[:, 0] + (t[:, 1] - t[:, 0]) * u[:, :1] + (t[:, 2] - t[:, 0]) * u[:, 1:]
        points = points[np.linalg.norm(points, axis=1) < NEAR]
        if len(points) < 50:
            bad.append(f"{name} has nothing to hold")
            continue
        r = np.array([reach(points, w) for w in WAYS])
        lean = np.degrees(np.arccos(min(abs(WAYS[r.argmin()] @ thumb), 1)))
        if r.min() < HANDLE and lean > LEAN:                                     # anything thicker isn't a handle, and can be held in more than one way
            bad.append(f"{name} isn't along its handle: {lean:.0f} degrees off")
        if name == "Grip_Main" and "Tip" in at:
            tip = at["Tip"][:3, 3] - spot
            tip = tip / np.linalg.norm(tip)
            if tip @ thumb < .5 and tip @ knuckles < .7:
                bad.append(f"Tip is behind the hand: {tip @ thumb:.2f} toward the thumb, {tip @ knuckles:.2f} past the knuckles")
    return bad


if __name__ == "__main__":
    files = []
    for a in sys.argv[1:]:
        a = os.path.abspath(a)
        files += [os.path.join(d, f) for d, _, fs in os.walk(a) for f in fs if f.endswith(".glb")] if os.path.isdir(a) else [a] * a.endswith(".glb")
    files = files or sorted(published())
    with ProcessPoolExecutor(min(8, len(files) or 1)) as pool:
        found = [(f, b) for f, b in zip(files, pool.map(check, files)) if b is not None]
    wrong = [(f, x) for f, b in found for x in b]
    for f, x in wrong:
        print(f"GRIP {os.path.relpath(os.path.join(ROOT, f), ROOT) if os.path.splitdrive(f)[0] in ('', os.path.splitdrive(ROOT)[0]) else f}: {x}")
    print(f"GRIPS {len(found)} things held, {len(wrong)} wrong" if wrong else f"GRIPS OK {len(found)} things held")
    sys.exit(bool(wrong))
