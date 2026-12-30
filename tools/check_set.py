"""Technical check of every .glb in a culture's folder, without Blender:  python check_set.py <folder> [...]

Reads the files directly and lists size, drawn triangles, clips and problems: missing UVs or normals, broken images,
bad numbers, node-name gaps, clips that don't move anything. It can't judge looks. FIX lines need work; NOTE lines need a look.
"""
import json
import os
import re
import struct
import sys

import numpy as np

KIND = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
MOVES = {"Idle", "Walk", "Run", "Turn_L", "Turn_R", "Sit", "Stand_Up", "Console", "Talk", "Aim", "Hit", "Fall"}


def load(path):
    raw = open(path, "rb").read()
    magic, _, total = struct.unpack("<III", raw[:12])
    assert magic == 0x46546C67 and total == len(raw), "not a complete .glb"
    n = struct.unpack("<I", raw[12:16])[0]
    j = json.loads(raw[20:20 + n])
    return j, raw[28 + n:] if len(raw) > 20 + n else b""


def values(j, blob, i):
    a = j["accessors"][i]
    if "bufferView" not in a:
        return np.zeros((a["count"], WIDTH[a["type"]]))
    v = j["bufferViews"][a["bufferView"]]
    d, w = np.dtype(KIND[a["componentType"]]), WIDTH[a["type"]]
    start, step = v.get("byteOffset", 0) + a.get("byteOffset", 0), v.get("byteStride", d.itemsize * w)
    if step == d.itemsize * w:
        return np.frombuffer(blob, d, a["count"] * w, start).reshape(-1, w)
    return np.ndarray((a["count"], w), d, blob, start, (step, d.itemsize))


def check(path):
    fix, note = [], []
    j, blob = load(path)
    nodes, meshes = j.get("nodes", []), j.get("meshes", [])
    hidden = lambda n: re.match(r"(Collision|Trigger|Icosphere)", n.get("name", ""))
    tris, plain, lods = 0, [], 0
    size = {}
    for k, m in enumerate(meshes):
        t = 0
        for p in m["primitives"]:
            at = p["attributes"]
            t += (j["accessors"][p["indices"]]["count"] if "indices" in p else j["accessors"][at["POSITION"]]["count"]) // 3
            if "TEXCOORD_0" not in at:
                plain.append(m.get("name"))
            if "NORMAL" not in at:
                fix.append(f"no normals: {m.get('name')}")
            box = j["accessors"][at["POSITION"]]
            if not np.isfinite(np.array(box.get("min", [0]) + box.get("max", [0]))).all():
                fix.append(f"bad coordinates: {m.get('name')}")
        size[k] = t
    shown = {}
    for n in nodes:
        if "mesh" in n and not hidden(n):
            tris += size[n["mesh"]]
            shown.setdefault(n["mesh"], n.get("name"))
    bare = sorted({meshes[k].get("name", "?") for k in shown if meshes[k].get("name") in plain})
    if bare:
        fix.append(f"no UVs on {len(bare)}: {', '.join(map(str, bare[:4]))}")
    for i in j.get("images", []):
        if "bufferView" not in i:
            fix.append(f"image not packed: {i.get('uri', '?')[:60]}")
    for m in j.get("materials", []):
        if m.get("name", "").startswith("Material"):
            note.append(f"unnamed material {m['name']}")
    names = [n.get("name", "") for n in nodes]
    twins = sorted({n for n in names if n and names.count(n) > 1})
    if twins:
        fix.append(f"duplicate node names: {twins[:4]}")
    groups = {}
    for n in names:
        m = re.match(r"^([A-Z][A-Za-z]+)_(\d\d)$", n)
        if m:
            groups.setdefault(m[1], []).append(int(m[2]))
    for g, ks in groups.items():
        if sorted(ks) != list(range(1, len(ks) + 1)):
            note.append(f"{g} numbering has gaps or starts late: {sorted(ks)[:8]}")
    clips = {}
    for a in j.get("animations", []):
        moving, length = 0, 0
        for c in a["channels"]:
            s = a["samplers"][c["sampler"]]
            v = values(j, blob, s["output"])
            length = max(length, float(values(j, blob, s["input"]).max()))
            moving += bool(np.ptp(v, axis=0).max() > 1e-4)
        clips[a.get("name", "?")] = length
        if not moving:
            fix.append(f"clip {a.get('name')} moves nothing")
    print(f"  {os.path.relpath(path, ROOT)}: {len(open(path, 'rb').read()) / 1e6:.1f} MB, {tris:,} triangles drawn, {len(nodes)} nodes, "
          f"{len(j.get('materials', []))} materials, {len(j.get('images', []))} images")
    if groups:
        print("     nodes:", ", ".join(f"{g} {len(k)}" for g, k in sorted(groups.items())))
    if clips:
        print("     clips:", ", ".join(f"{n} {t:.1f}s" for n, t in clips.items()))
    for t in fix:
        print("     FIX ", t)
    for t in note[:6]:
        print("     NOTE", t)
    return names, clips, len(fix)


if __name__ == "__main__":
    for ROOT in sys.argv[1:]:
        ROOT = os.path.abspath(ROOT)
        print("==", os.path.basename(ROOT))
        all_names, all_clips, bad, moves = set(), set(), 0, set()
        for d, _, files in os.walk(ROOT):
            if os.path.basename(d) == "bodies":
                files = files[:0] if "-v" not in sys.argv else files
            for f in sorted(files):
                if f.endswith(".glb"):
                    try:
                        n, c, k = check(os.path.join(d, f))
                    except Exception as e:
                        n, c, k = [], {}, 1
                        print(f"  {f}: FIX can't be read: {e!r}")
                    all_names |= set(n)
                    all_clips |= set(c)
                    bad += k
        want = {"crew-profile.md": "crew profile", "home-system/system_data.json": "home system", "capital/capital.glb": "capital city",
                "effects/shield.glb": "shield", "space/derelict.glb": "derelict", "space/beacon.glb": "beacon",
                "space/satellite_a.glb": "satellite A", "space/satellite_b.glb": "satellite B"}
        for path, what in want.items():
            if not os.path.exists(os.path.join(ROOT, path)):
                print("  MISSING", what, path)
        if not MOVES <= all_clips:
            print("  MISSING movement clips:", sorted(MOVES - all_clips))
        for word in ("RCS", "Main", "FTL", "Muzzle", "Launcher", "Tractor", "Dock", "Port", "Airlock", "Escape", "Grab", "Trigger"):
            if not any(n.startswith(word + "_") for n in all_names):
                print("  MISSING nodes", word + "_nn")
        for word in ("_Inner_Open", "EVA_Float", "EVA_Walk", "EVA_Reach"):
            if not any(word in c for c in all_clips):
                print("  MISSING clip", word)
        have = set(re.match(r"\d+", f)[0] for f in os.listdir(os.path.join(ROOT, "renders")) if re.match(r"\d+", f)) if os.path.isdir(os.path.join(ROOT, "renders")) else set()
        print("  pictures missing:", [n for n in map(str, [*range(1, 29), *range(31, 36), *range(50, 54)]) if n not in have] or "none")
        print("  files needing fixes:", bad)
