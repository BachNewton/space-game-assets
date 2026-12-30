"""Checks the finished files without Blender: python check.py
Thrusters: with the origin at the centre of mass, can a mix of pushes move and turn the ship both ways on every axis?
Also triangle limits, node counts, port height, materials and lifeboat places."""
import json
import os
import re
import struct
import sys

import numpy as np
from scipy.optimize import linprog

HERE = os.path.dirname(os.path.abspath(__file__))
LIMIT = {"slow_and_certain": 60000, "the_scenic_route": 60000, "stubborn_ounce": 60000, "nearest_hand": 60000, "kitchen_table": 35000,
         "every_half_hour": 35000, "slow_and_certain_damaged": 60000, "kitchen_table_derelict": 35000,
         "kitchen_table_engine_room": 40000, "nearest_hand_ward": 40000}
C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])                       # glTF axes to the ship axes used in the profile


def load(path):
    raw = open(path, "rb").read()
    return json.loads(raw[20:20 + struct.unpack("<I", raw[12:16])[0]])


def world(j):
    out = {}

    def local(n):
        m = np.eye(4)
        x, y, z, w = n.get("rotation", [0, 0, 0, 1])
        m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                              [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * np.array(n.get("scale", [1, 1, 1]))
        m[:3, 3] = n.get("translation", [0, 0, 0])
        return m

    def go(i, m):
        out[i] = m @ local(j["nodes"][i])
        for c in j["nodes"][i].get("children", []):
            go(c, out[i])
    for r in j["scenes"][0]["nodes"]:
        go(r, np.eye(4))
    return out


bad = 0
for f in sorted(x for x in os.listdir(HERE) if x.endswith(".glb")):
    name, j = f[:-4], load(os.path.join(HERE, f))
    w = world(j)
    tris, lo, hi = 0, np.full(3, 1e9), np.full(3, -1e9)
    at = {}
    for i, n in enumerate(j["nodes"]):
        at[n.get("name", "")] = w[i]
        if "mesh" in n and not re.match("Collision|Trigger", n.get("name", "")):
            for p in j["meshes"][n["mesh"]]["primitives"]:
                tris += j["accessors"][p["indices"]]["count"] // 3
                a = j["accessors"][p["attributes"]["POSITION"]]
                for c in np.array(np.meshgrid(*zip(a["min"], a["max"]))).reshape(3, -1).T:
                    v = C @ (w[i] @ np.r_[c, 1])[:3]
                    lo, hi = np.minimum(lo, v), np.maximum(hi, v)
    size = hi - lo
    mats = sorted({m["name"] for m in j["materials"]})
    clips = [a["name"] for a in j.get("animations", [])]
    print(f"\n{f}: {os.path.getsize(os.path.join(HERE, f)) / 1e6:.1f} MB, {tris:,} triangles, {size[0]:.1f} x {size[1]:.1f} x {size[2]:.1f} m, {len(mats)} materials")
    print("  clips:", ", ".join(clips))
    if name in LIMIT and tris > LIMIT[name]:
        print("  PROBLEM over the triangle limit", LIMIT[name])
        bad += 1
    count = {}
    for n in at:
        m = re.match(r"([A-Za-z]+)_(\d\d)$", n)
        if m:
            count[m[1]] = count.get(m[1], 0) + 1
    print("  nodes:", ", ".join(f"{k} {v}" for k, v in sorted(count.items()) if k not in ("Finger", "Bed", "Unit")))
    if name in LIMIT and "room" not in name and "ward" not in name:
        for need in ("Livery", "Livery_Trim"):
            if need not in mats:
                print("  PROBLEM no", need)
                bad += 1
    jets = [(C @ m[:3, 3], C @ (m[:3, :3] @ np.array([0, 0, 1]))) for n, m in at.items() if re.match(r"(RCS|Main)_\d\d$", n)]
    if jets and "damaged" not in name and "derelict" not in name:
        W = np.array([np.r_[-d, np.cross(p, -d)] for p, d in jets]).T     # push is opposite to the exhaust
        W[3:] /= size.max() / 2
        res = {}
        for k, axis in enumerate(("x", "y", "z", "turn x", "turn y", "turn z")):
            for s in (1, -1):
                e = np.zeros(6)
                e[k] = s
                r = linprog(np.ones(W.shape[1]), A_eq=W, b_eq=e, bounds=(0, None))
                res[axis, s] = r.success
        lost = [f"{a}{'+' if s > 0 else '-'}" for (a, s), ok in res.items() if not ok]
        print("  thrusters:", "all twelve moves work" if not lost else "PROBLEM cannot do " + ", ".join(lost))
        bad += bool(lost)
    for n, m in at.items():
        if re.match(r"Port_\d\d$", n):
            z = (C @ m[:3, 3])[2]
            if abs(z) > .01:
                print("  PROBLEM", n, "stands at height", round(z, 2))
                bad += 1
print("\nPROBLEMS:", bad)
