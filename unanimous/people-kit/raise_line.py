"""Lifts the light line of a finished kit a little further off the cloth below the waist, so it stays clear in the fold when seated.

    python raise_line.py <kit.glb> [...]     (no Blender needed; build_kit.py runs it by itself, and a second run changes nothing)
"""
import json
import struct
import sys
import numpy as np

UP = .0016                                                                         # m


def raise_line(path):
    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    j, blob = json.loads(raw[20:20 + n]), bytearray(raw[28 + n:])
    if j["asset"].get("extras", {}).get("line_raised"):
        return print("LINE was raised before", path)
    done = set()

    def corners(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        return np.frombuffer(bytes(blob), {5121: "u1", 5123: "<u2", 5125: "<u4"}[a["componentType"]], a["count"], v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, 3).astype(int)

    def view(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        return np.ndarray((a["count"], 3), "<f4", blob, v.get("byteOffset", 0) + a.get("byteOffset", 0), (v.get("byteStride", 12), 4))
    for node in j["nodes"]:
        if "mesh" in node and node["name"].startswith("Body_"):
            for p in j["meshes"][node["mesh"]]["primitives"]:
                at = p["attributes"]["POSITION"]
                if j["materials"][p["material"]]["name"].startswith("Joined seam") and at not in done:
                    done.add(at)
                    P = view(at)
                    _, one = np.unique(np.round(P, 5), axis=0, return_inverse=True)   # points split for shading move together
                    one = one.ravel()
                    T = one[corners(p["indices"])]
                    at_ = np.zeros((one.max() + 1, 3))
                    at_[one] = P
                    N = np.zeros_like(at_)
                    for i in range(3):
                        np.add.at(N, T[:, i], np.cross(at_[T[:, 1]] - at_[T[:, 0]], at_[T[:, 2]] - at_[T[:, 0]]))
                    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
                    e, c = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0, return_counts=True)
                    N[e[c == 1].ravel()] = 0                                       # its outer edges stay tucked in
                    P += (N * UP * np.clip((1.04 - at_[:, 1:2]) / .12, 0, 1))[one]
                    j["accessors"][at].update(min=P.min(0).tolist(), max=P.max(0).tolist())
    j["asset"].setdefault("extras", {})["line_raised"] = UP
    text = json.dumps(j, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    open(path, "wb").write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(blob)) + struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))
    print("LINE raised in", len(done), "outfits:", path)


if __name__ == "__main__":
    for f in sys.argv[1:]:
        raise_line(f)
