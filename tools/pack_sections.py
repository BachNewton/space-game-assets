"""Makes a file of breakaway sections small, without changing what it looks like:  python tools/pack_sections.py <damage/<name>_sections.glb> ...

The last step after the sections are built and parted (finish.py), safe to run again. What it does:
    shared      most of a hurt section is still the whole one. Both draw from the same points, each with its own list of triangles
    whole numbers  for directions (4 bytes instead of 12) and picture places (4 instead of 8): the glTF extensions KHR_mesh_quantization and KHR_texture_transform
    left out    picture places where a material has no picture, and tones where all are white
Names, nodes, materials, clips and triangles stay as they are.
"""
import math
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zfight import load, save, values  # noqa: E402

GROUP = re.compile(r"^(?:Near_)?(.+?)(?:_Hull|_Hurt|_Inside_Intact|_Intact)$")
ORDER = ("_Hull", "_Intact", "_Hurt")


def textured(j):
    """Which materials show a picture, and so need picture places."""
    keys = ("normalTexture", "occlusionTexture", "emissiveTexture")
    return [any(k in m for k in keys) or any(k.endswith("Texture") for k in m.get("pbrMetallicRoughness", {})) for m in j.get("materials", [])]


class Pool:
    """The points of one group of meshes with one material: each is kept once."""

    def __init__(self):
        self.seen, self.P, self.N, self.U, self.C, self.n = {}, [], [], [], [], 0

    def take(self, P, N, U, C):
        """Where these points are in the pool. New ones are added."""
        key = np.concatenate([np.round(P * 2000), np.round(U * 1000) if U is not None else np.zeros((len(P), 1)), C.astype(float)], 1).astype("<i4")
        key = np.ascontiguousarray(key).view(f"V{key.shape[1] * 4}").ravel()
        one, back = np.unique(key, return_inverse=True)
        out, near, new = np.empty(len(P), np.int64), .995, []
        order = np.argsort(back, kind="stable")
        ends = np.searchsorted(back[order], np.arange(len(one) + 1))
        for k, kb in enumerate(one.tolist()):
            have = self.seen.setdefault(kb, [])
            for i in order[ends[k]:ends[k + 1]].tolist():
                n = N[i]
                for at, m in have:
                    if n[0] * m[0] + n[1] * m[1] + n[2] * m[2] > near:
                        out[i] = at
                        break
                else:
                    have.append((self.n, n))
                    out[i] = self.n
                    self.n += 1
                    new.append(i)
        self.P.append(P[new]), self.N.append(np.array([N[i] for i in new]).reshape(-1, 3)), self.C.append(C[new])
        if U is not None:
            self.U.append(U[new])
        return out


def pack(path):
    j, blob = load(path)
    if "KHR_mesh_quantization" in j.get("extensionsUsed", []):
        return print(f"PACKED {os.path.basename(path)} before, nothing to do")
    N, A, before = j["nodes"], j["accessors"], os.path.getsize(path)
    user = {}
    for i, n in enumerate(N):
        if "mesh" in n:
            user.setdefault(n["mesh"], i)
    pic, bins, views, accs = textured(j), [], [], []
    size = [0]

    def view(raw, target=None, stride=None):
        raw = bytes(raw)
        views.append({"buffer": 0, "byteOffset": size[0], "byteLength": len(raw), **({"target": target} if target else {}), **({"byteStride": stride} if stride else {})})
        raw += b"\0" * (-len(raw) % 4)
        bins.append(raw)
        size[0] += len(raw)
        return len(views) - 1

    def accessor(v, kind, count, wide, **more):
        accs.append({"bufferView": v, "componentType": kind, "count": count, "type": wide, **more})
        return len(accs) - 1

    # one pool for the meshes of a section that stand at the same place and may share points; every other mesh has its own
    jobs = []
    for m, mesh in enumerate(j["meshes"]):
        name = N[user[m]]["name"] if m in user else mesh.get("name", str(m))
        g = GROUP.match(name)
        fine = name.startswith("Near_")
        key = ("Near " if fine else "") + g[1] if g else f"mesh {m}"
        rank = next((i for i, e in enumerate(ORDER) if name.endswith(e)), 0)
        for q in mesh["primitives"]:
            jobs.append((key, q.get("material", -1), rank, m, q))
    pools, lists = {}, []
    for key, mat, rank, m, q in sorted(jobs, key=lambda x: (x[0], x[1], x[2], x[3])):
        a = q["attributes"]
        I = values(j, blob, q["indices"]).ravel().astype(np.int64)
        used, I = np.unique(I, return_inverse=True)
        P = values(j, blob, a["POSITION"])[used].astype(float)
        D = values(j, blob, a["NORMAL"])[used].astype(float)[:, :3]
        D /= np.maximum(np.linalg.norm(D, axis=1), 1e-9)[:, None]
        U = values(j, blob, a["TEXCOORD_0"])[used].astype(float) if "TEXCOORD_0" in a and (mat < 0 or pic[mat]) else None
        if "COLOR_0" in a:
            C = values(j, blob, a["COLOR_0"])[used]
            top = {5121: 255, 5123: 65535}.get(A[a["COLOR_0"]]["componentType"], 1)
            C = np.round(C / top * 255).astype(np.uint8)
            C = np.pad(C, ((0, 0), (0, 4 - C.shape[1])), constant_values=255)
        else:
            C = np.full((len(P), 4), 255, np.uint8)
        pool = pools.setdefault((key, mat, U is None), Pool())
        I = pool.take(P, D.tolist(), U, C)[I.ravel()].reshape(-1, 3)
        lists.append((pool, I, q))
    fine = {}                                        # picture places as whole numbers: how many make one turn of the picture, by material
    for (_, mat, _), pool in pools.items():
        if pool.U:
            U = np.concatenate(pool.U)
            pool.mat, pool.low = mat, np.floor(U.min(0))                  # pictures repeat, so whole turns can go
            fine[mat] = min(fine.get(mat, 2 ** 15), 2.0 ** math.floor(math.log2(65535 / max((U - pool.low).max(), 1))))
    for mat, k in fine.items():
        m = j["materials"][mat]
        for t in [v for q in (m, m.get("pbrMetallicRoughness", {})) for n, v in q.items() if n.endswith("Texture")]:
            x = t.setdefault("extensions", {}).setdefault("KHR_texture_transform", {})
            x["scale"] = [s / k for s in x.get("scale", (1, 1))]
    for pool in pools.values():
        P, D, C = np.concatenate(pool.P).astype("<f4"), np.concatenate(pool.N), np.concatenate(pool.C)
        a = {"POSITION": accessor(view(P.tobytes(), 34962), 5126, len(P), "VEC3", min=P.min(0).tolist(), max=P.max(0).tolist())}
        D = np.pad(np.round(D * 127).astype("i1"), ((0, 0), (0, 1)))
        a["NORMAL"] = accessor(view(D.tobytes(), 34962, 4), 5120, len(P), "VEC3", normalized=True)
        if pool.U:
            a["TEXCOORD_0"] = accessor(view(np.round((np.concatenate(pool.U) - pool.low) * fine[pool.mat]).astype("<u2").tobytes(), 34962), 5123, len(P), "VEC2")
        if (C < 255).any():
            a["COLOR_0"] = accessor(view(C.tobytes(), 34962), 5121, len(P), "VEC4", normalized=True)
        pool.a, pool.kind = a, ("<u2", 5123) if len(P) < 65536 else ("<u4", 5125)
    for pool, I, q in lists:
        q["attributes"] = dict(pool.a)
        q["indices"] = accessor(view(I.astype(pool.kind[0]).tobytes(), 34963), pool.kind[1], I.size, "SCALAR")
    old = {}

    def keep(i):                                     # clips
        if i not in old:
            a = A[i]
            accs.append({**{k: v for k, v in a.items() if k != "byteOffset"}, "bufferView": view(np.ascontiguousarray(values(j, blob, i)).tobytes())})
            old[i] = len(accs) - 1
        return old[i]
    for c in j.get("animations", []):
        for s in c["samplers"]:
            s["input"], s["output"] = keep(s["input"]), keep(s["output"])
    for im in j.get("images", []):
        v = j["bufferViews"][im["bufferView"]]
        o = v.get("byteOffset", 0)
        im["bufferView"] = view(blob[o:o + v["byteLength"]])
    j["accessors"], j["bufferViews"], j["buffers"] = accs, views, [{"byteLength": size[0]}]
    for k in ("extensionsUsed", "extensionsRequired"):
        j[k] = sorted({*j.get(k, []), "KHR_mesh_quantization", *(["KHR_texture_transform"] if fine else [])})
    save(path, j, b"".join(bins))
    print(f"PACKED {os.path.basename(path)}: {before / 1e6:.1f} MB to {os.path.getsize(path) / 1e6:.1f} MB, {sum(p.n for p in pools.values()):,} points, {sum(len(i) for _, i, _ in lists):,} triangles")


if __name__ == "__main__":
    for f in sys.argv[1:]:
        pack(f)
