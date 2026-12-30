"""Gives characters the empty nodes a game hangs held items on (Hand_L, Hand_R, Pack), in the same frame as the Grip nodes on items.

    python kit_sockets.py <people-kit folder or character.glb> [...]        safe to run again; people_kit.py calls it after every build

A kit takes them from its own base character, a civilian from the crew member of its set. Where neither has any, the shared hand is used.

Plain Python: it only adds nodes to the .glb's description, so meshes, clips and pictures stay byte for byte the same.
"""
import glob
import json
import os
import struct
import sys

NAMES = ("Hand_L", "Hand_R", "Pack")


def read(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    return json.loads(b[20:20 + n]), b[20 + n:]


def sockets(path):
    """{name: (parent bone, node)} of the empty nodes on a character."""
    j, _ = read(path)
    up = {c: i for i, n in enumerate(j["nodes"]) for c in n.get("children", [])}
    return {n["name"]: (j["nodes"][up[i]], n) for i, n in enumerate(j["nodes"]) if n.get("name") in NAMES and i in up and "mesh" not in n}


def shared(path):
    """The shared skeleton's own hands, sized by how high the hips sit."""
    nodes = {n.get("name"): n for n in read(path)[0]["nodes"]}
    k = nodes["hips"]["translation"][1] / .96
    return {n: (nodes[b], dict(name=n, translation=[s * .0257 * k, .0705 * k, -.0215 * k], rotation=[-.6638, s * .2418, s * .2418, .6638]))
            for n, b, s in (("Hand_L", "hand_L", -1), ("Hand_R", "hand_R", 1))}


def add(path):
    path = os.path.abspath(path)
    if os.path.isdir(path):
        kit = os.path.join(path, json.load(open(os.path.join(path, "kit.json"), encoding="utf-8"))["file"])
        base = os.path.join(path, json.load(open(os.path.join(path, "spec.json"), encoding="utf-8"))["base"])
    else:
        crew = glob.glob(os.path.join(os.path.dirname(os.path.dirname(path)), os.path.basename(path).split("_")[0] + "_crew.glb"))
        kit, base = path, crew[0] if crew and os.path.basename(os.path.dirname(path)) == "civilians" else path
    j, rest = read(kit)
    have = {n.get("name"): n for n in j["nodes"]}
    done, off = [], 0.0
    for name, (bone, node) in (sockets(base) or shared(base)).items():
        if name in have:
            continue
        mine = have[bone["name"]]
        for k in ("translation", "rotation"):                    # the offset only holds if both skeletons rest alike
            off = max([off] + [abs(a - b) for a, b in zip(mine.get(k, []), bone.get(k, []))])
        j["nodes"].append({k: v for k, v in node.items() if k in ("name", "translation", "rotation", "scale")})
        mine.setdefault("children", []).append(len(j["nodes"]) - 1)
        done.append(name)
    if done:
        d = json.dumps(j, separators=(",", ":")).encode()
        d += b" " * (-len(d) % 4)
        with open(kit + ".new", "wb") as f:
            f.write(struct.pack("<4sII", b"glTF", 2, 20 + len(d) + len(rest)) + struct.pack("<I4s", len(d), b"JSON") + d + rest)
        os.replace(kit + ".new", kit)
    return done, off, sorted(sockets(kit))


if __name__ == "__main__":
    for f in sys.argv[1:]:
        done, off, has = add(f)
        print("SOCKETS", f, "added", done, f"bones differ by {off:.5f}" if done else "", "has", has)
