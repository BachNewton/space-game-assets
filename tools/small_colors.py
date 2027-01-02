"""For build scripts: makes the vertex colors of a finished .glb four times smaller.  python tools/small_colors.py <file.glb> ..."""
import json
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_set import load, values  # noqa: E402


def small_colors(path):
    """Stores the shading of each corner as bytes. Blender writes it as decimals, which takes four times the room and looks the same."""
    j, blob = load(path)
    was = {p["attributes"]["COLOR_0"] for m in j.get("meshes", []) for p in m["primitives"] if "COLOR_0" in p["attributes"]}
    new = {}
    for i in was:
        a = j["accessors"][i]
        if a["componentType"] == 5126:
            v = values(j, blob, i)
            rgba = np.ones((len(v), 4))
            rgba[:, :v.shape[1]] = v
            new[a["bufferView"]] = np.round(np.clip(rgba, 0, 1) * 255).astype("u1").tobytes()
            a.update(componentType=5121, normalized=True, type="VEC4", byteOffset=0)
            a.pop("min", None), a.pop("max", None)
    out = bytearray()
    for i, v in enumerate(j["bufferViews"]):
        data = new.get(i) or blob[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]
        out += b"\0" * (-len(out) % 4)
        v["byteOffset"], v["byteLength"] = len(out), len(data)
        if i in new:
            v.pop("byteStride", None)
        out += data
    j["buffers"][0]["byteLength"] = len(out)
    text = json.dumps(j, separators=(",", ":"), ensure_ascii=False).encode()
    text += b" " * (-len(text) % 4)
    out += b"\0" * (-len(out) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<IIIII", 0x46546C67, 2, 28 + len(text) + len(out), len(text), 0x4E4F534A) + text + struct.pack("<II", len(out), 0x004E4942) + out)


if __name__ == "__main__":
    for name in sys.argv[1:]:
        small_colors(name)
