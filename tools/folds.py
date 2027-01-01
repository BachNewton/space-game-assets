"""Lets the folds of the clothes follow the joints, in every body clip of a person.

    python tools/folds.py <person.glb> ...          after retarget.py, and again whenever the body clips change

sew.py gave the clothes shapes such as Fold_Elbow_L. A shape is fully mixed in when its joint is bent as far as it was when the cloth was hung (an elbow at 85 degrees,
a thigh or a knee as in a chair), and not at all when somebody stands. This script reads the joints in each clip and writes the shapes' weights into the same clip, as
ordinary glTF animation, so every engine that plays the clip moves the folds too, and blends them when it blends clips. It also gives the shapes their normals, or light would
still show the old folds. A game that bends joints by itself (reaching, looking, ragdolls) can work out the weights from the numbers in the mesh's "extras": see RULES.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import movement as mv  # noqa: E402
from movement import C, Glb, unit  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = {"elbow": "angle between upper arm and forearm, from `from_deg` (0) to `to_deg` (1)", "knee": "angle between thigh and shin, likewise",
         "sit": "how far the thigh points forward from straight down, seen from the hips, likewise",
         "half": "1 - |2 s - 1|, where s is the same leg's `sit` from 0 to 1. A garment with a half shape takes 2 s - 1 (never below 0) as its `sit`", "step": "s of this leg minus s of the other, 0 to 1.1",
         "deep": "how far s goes on from `from_s` (0) to `to_s` (1), for a thigh raised higher than in a chair",
         "crouch": "the same as deep, with its own `from_s` and `to_s`, times (s of this leg minus s of the other) / `apart`, 0 to 1: one knee high and the other low",
         "arm": "the upper arm's direction seen from the chest (glTF axes: x his left, y up, z forward); see folds.py for the sum"}
CROUCH = (.72, 1.05)                            # the same as in sew.py
DEEP = (1.05, 1.5)
APART = .5
SPREAD = np.radians(42)                          # how near the arm has to be to a pose to take on its folds
TYPES = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}


def read(g, i):
    """Any accessor of numbers, also one that only lists what differs from zero."""
    a = g.j["accessors"][i]
    w = {"SCALAR": 1, "VEC3": 3}[a["type"]]
    out = g.array(i).astype(np.float32).copy() if "bufferView" in a else np.zeros((a["count"], w), np.float32)
    if "sparse" in a:
        s = a["sparse"]
        view = lambda k, t, m: np.frombuffer(bytes(g.bin), t, s["count"] * m, g.j["bufferViews"][s[k]["bufferView"]].get("byteOffset", 0) + s[k].get("byteOffset", 0))
        out[view("indices", TYPES[s["indices"]["componentType"]], 1)] = view("values", np.float32, w).reshape(-1, w)
    return out


def sparse(g, full):
    """Stores points that hardly any of differ from zero."""
    on = np.flatnonzero(np.abs(full).max(1) > 0)
    on = on if len(on) else np.array([0])
    views = []
    short = len(full) < 65536
    for arr in (on.astype(np.uint16 if short else np.uint32), full[on].astype(np.float32)):
        g.bin += b"\0" * (-len(g.bin) % 4)
        g.j["bufferViews"].append(dict(buffer=0, byteOffset=len(g.bin), byteLength=arr.nbytes))
        g.bin += arr.tobytes()
        views.append(len(g.j["bufferViews"]) - 1)
    g.j["accessors"].append(dict(componentType=5126, count=len(full), type="VEC3", min=[float(x) for x in full.min(0)], max=[float(x) for x in full.max(0)],
                                 sparse=dict(count=len(on), indices=dict(bufferView=views[0], componentType=5123 if short else 5125), values=dict(bufferView=views[1]))))
    return len(g.j["accessors"]) - 1


def slim(g, least=5e-5):
    """Makes the file smaller without a visible change: shapes keep only the points that they move by more than `least` meters, with indices of two bytes where
    those suffice, and data that nothing refers to any more is left out."""
    for m in g.j["meshes"]:
        for p in m["primitives"]:
            for t in p.get("targets", []):
                keep = np.linalg.norm(read(g, t["POSITION"]), axis=1) > least if "POSITION" in t else None
                for k, i in t.items():
                    full = read(g, i)
                    if keep is not None and k == "POSITION":
                        full[~keep] = 0
                    t[k] = sparse(g, full)
    j = g.j
    used = {}
    fresh = lambda i: used.setdefault(i, len(used))
    for m in j["meshes"]:
        for p in m["primitives"]:
            p["attributes"] = {k: fresh(i) for k, i in p["attributes"].items()}
            p["indices"] = fresh(p["indices"])
            for t in p.get("targets", []):
                t.update({k: fresh(i) for k, i in t.items()})
    for a in j.get("animations", []):
        for s in a["samplers"]:
            s["input"], s["output"] = fresh(s["input"]), fresh(s["output"])
    for s in j.get("skins", []):
        if "inverseBindMatrices" in s:
            s["inverseBindMatrices"] = fresh(s["inverseBindMatrices"])
    j["accessors"] = [j["accessors"][i] for i in used]
    views, seen, data = [], {}, bytearray()

    def moved(i):
        if i not in seen:
            v = dict(j["bufferViews"][i])
            at = v.get("byteOffset", 0)
            data.extend(b"\0" * (-len(data) % 4))
            v["byteOffset"], seen[i] = len(data), len(views)
            data.extend(g.bin[at:at + v["byteLength"]])
            views.append(v)
        return seen[i]
    for a in j["accessors"]:
        for d in (a, *([a["sparse"]["indices"], a["sparse"]["values"]] if "sparse" in a else [])):
            if "bufferView" in d:
                d["bufferView"] = moved(d["bufferView"])
    for i in j.get("images", []):
        if "bufferView" in i:
            i["bufferView"] = moved(i["bufferView"])
    j["bufferViews"], g.bin = views, data


def normals(P, T):
    n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    out = np.stack([np.bincount(T.ravel(), np.repeat(n[:, k], 3), len(P)) for k in range(3)], 1)
    return unit(out)


def light(g, mesh):
    """Normals for every shape of one garment, worked out across its seams."""
    prims = mesh["primitives"]
    if all("NORMAL" in t for p in prims for t in p["targets"]):
        return
    P = [read(g, p["attributes"]["POSITION"]) for p in prims]
    at = np.r_[0, np.cumsum([len(p) for p in P])]
    allp = np.concatenate(P)
    _, first, same = np.unique(np.round(allp, 5), axis=0, return_index=True, return_inverse=True)
    same = same.ravel()
    T = np.concatenate([same[g.array(p["indices"]).ravel().astype(int).reshape(-1, 3) + a] for p, a in zip(prims, at)])
    T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])]
    base = normals(allp[first].astype(float), T)
    for k in range(len(prims[0]["targets"])):
        d = np.concatenate([read(g, p["targets"][k]["POSITION"]) for p in prims])
        n = normals((allp + d)[first].astype(float), T) - base
        n *= np.clip(np.abs(n).max(1, keepdims=True) / .030 - 1, 0, 1)
        for p, a, b in zip(prims, at, at[1:]):
            p["targets"][k]["NORMAL"] = sparse(g, n[same[a:b]].astype(np.float32))


def turns(g, rig, a):
    """Every bone's turn against the rest pose in each frame of a clip, and the clip's times."""
    of = {n: k for k, n in enumerate(rig.ids)}
    t = max((g.floats(s["input"])[:, 0] for s in a["samplers"]), key=len)
    Q = {}
    for c in a["channels"]:
        if c["target"]["path"] == "rotation" and c["target"]["node"] in of:
            s = a["samplers"][c["sampler"]]
            q = g.floats(s["output"])
            Q[of[c["target"]["node"]]] = unit(np.stack([np.interp(t, g.floats(s["input"])[:, 0], q[:, i]) for i in range(4)], 1))
    W = np.zeros((len(t), len(rig.ids), 3, 3))
    for k in rig.order:
        q = Q.get(k)
        x, y, z, w = (np.tile(g.j["nodes"][rig.ids[k]].get("rotation", [0, 0, 0, 1]), (len(t), 1)) if q is None else q).T
        L = np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1).reshape(-1, 3, 3)
        p = rig.parent[k]
        W[:, k] = (W[:, p] if p >= 0 else C @ rig.base[k][:3, :3]) @ L
    return t, W @ np.transpose(rig.R, (0, 2, 1))


def joints(rig, D):
    """What the folds depend on, for each frame: directions of the limbs as their parents see them."""
    see = lambda b, c, by: np.einsum("fji,fj->fi", D[:, rig.at[by]], np.einsum("fij,j->fi", D[:, rig.at[b]], unit(rig.p(c) - rig.p(b))))
    out = {}
    angle = lambda a, b: np.degrees(np.arccos(np.clip((a * b).sum(1), -1, 1)))
    for s in "LR":
        out["elbow_" + s] = angle(see("upper_arm_" + s, "forearm_" + s, "chest"), see("forearm_" + s, "hand_" + s, "chest"))
        out["knee_" + s] = angle(see("thigh_" + s, "shin_" + s, "hips"), see("shin_" + s, "foot_" + s, "hips"))
        d = see("thigh_" + s, "shin_" + s, "hips")
        out["sit_" + s] = np.degrees(np.arctan2(-d[:, 1], -d[:, 2] + 1e-9))
        out["sit_" + s] = np.where(out["sit_" + s] < -150, 0, out["sit_" + s])
        out["arm_" + s] = see("upper_arm_" + s, "forearm_" + s, "chest")
    return out


def hung(rig):
    """The same measures for the poses in which the cloth was hung."""
    from scipy.spatial.transform import Rotation as Ro
    with open(os.path.join(HERE, "garment_poses.json"), encoding="utf-8") as f:
        poses = json.load(f)
    out = {}
    for n, L in poses.items():
        D = np.zeros((1, len(rig.ids), 3, 3))
        for k in rig.order:
            l = Ro.from_quat(L[rig.names[k]]).as_matrix() if rig.names[k] in L else np.eye(3)
            D[0, k] = (D[0, rig.parent[k]] if rig.parent[k] >= 0 else np.eye(3)) @ l
        out[n] = joints(rig, D)
    return out


def weights(names, j, at):
    """How much of each shape, for each frame."""
    line = lambda k, a, b, top: np.clip((j[k] - at[a][k]) / (at[b][k] - at[a][k]), 0, top)
    out = []
    for n in names:
        kind, s = n[5:-2], n[-1]
        if kind == "Elbow":
            out.append(line("elbow_" + s, "idle", "sit", 1.2))
        elif kind == "Knee":
            out.append(line("knee_" + s, "idle", "sit", 1.15))
        elif kind == "Sit":
            a = line("sit_" + s, "idle", "sit", 1.15)
            out.append(np.maximum(0, 2 * a - 1).clip(0, 1.15) if f"Fold_Half_{s}" in names else a)
        elif kind in ("Half", "Step", "Deep", "Crouch"):
            a, b = (line("sit_" + q, "idle", "sit", 9) for q in (s, "R" if s == "L" else "L"))
            out.append(np.maximum(0, 1 - np.abs(2 * a - 1)) if kind == "Half" else np.clip(a - b, 0, 1.1) if kind == "Step" else np.clip((a - DEEP[0]) / (DEEP[1] - DEEP[0]), 0, 1.1) if kind == "Deep" else np.clip((a - CROUCH[0]) / (CROUCH[1] - CROUCH[0]), 0, 1.1) * np.clip((a - b) / APART, 0, 1))
        elif kind in ("Reach", "Raise"):
            c = np.stack([at[m]["arm_" + s][0] for m in ("idle", "reach", "raised")])
            near = lambda d: np.exp(-(np.arccos(np.clip(d @ c.T, -1, 1)) / SPREAD) ** 2)
            w = near(j["arm_" + s]) @ np.linalg.inv(near(c))
            out.append(np.clip(w[:, 1 if kind == "Reach" else 2], 0, 1.1))
        else:
            out.append(np.zeros(len(j["elbow_L"])))
    return np.stack(out, 1)


def pack(g):
    """Bone weights as 16-bit shares of 1 instead of 32-bit numbers: half the bytes, and a point moves by less than a hundredth of a millimeter."""
    done = {}
    for m in g.j["meshes"]:
        for p in m["primitives"]:
            i = p["attributes"].get("WEIGHTS_0")
            if i is None or g.j["accessors"][i]["componentType"] != 5126:
                continue
            if i not in done:
                w = g.array(i).astype(float)
                w = np.round(w / np.maximum(w.sum(1, keepdims=True), 1e-9) * 65535)
                w[np.arange(len(w)), w.argmax(1)] += 65535 - w.sum(1)
                raw = w.astype("<u2").tobytes()
                g.bin += b"\0" * (-len(g.bin) % 4)
                g.j["bufferViews"].append(dict(buffer=0, byteOffset=len(g.bin), byteLength=len(raw), target=34962))
                g.j["accessors"].append(dict(bufferView=len(g.j["bufferViews"]) - 1, componentType=5123, normalized=True, count=len(w), type="VEC4"))
                g.bin += raw
                done[i] = len(g.j["accessors"]) - 1
            p["attributes"]["WEIGHTS_0"] = done[i]


def main(path):
    g = Glb(path)
    rig = mv.Rig(g, dict(mv.DEFAULTS))
    at = hung(rig)
    clothes = {}
    for i, n in enumerate(g.j["nodes"]):
        m = g.j["meshes"][n["mesh"]] if "mesh" in n else {}
        names = m.get("extras", {}).get("targetNames", [])
        if any(x.startswith("Fold_") for x in names):
            clothes[i] = names
            light(g, m)
            m["extras"]["folds"] = {x: (dict(rule=x[5:-2].lower(), from_deg=round(float(at["idle"][x[5:-2].lower() + x[-2:]][0]), 1), to_deg=round(float(at["sit"][x[5:-2].lower() + x[-2:]][0]), 1)) if x[5:-2] in ("Elbow", "Knee", "Sit")
                                        else dict(rule=x[5:-2].lower(), **(dict(from_s=(DEEP if "Deep" in x else CROUCH)[0], to_s=(DEEP if "Deep" in x else CROUCH)[1]) if "Deep" in x or "Crouch" in x else {}), **(dict(apart=APART) if "Crouch" in x else {})) if x[5:-2] in ("Half", "Step", "Deep", "Crouch") else dict(rule="arm", at=[round(float(v), 3) for v in C.T @ at["reach" if "Reach" in x else "raised"]["arm_" + x[-1]][0]], rest=[round(float(v), 3) for v in C.T @ at["idle"]["arm_" + x[-1]][0]], spread_deg=42)) for x in names}
    if not clothes:
        raise SystemExit(f"{path}: no clothes with folds")
    hips = rig.ids[rig.at["hips"]]
    for a in g.j["animations"]:
        if not any(c["target"].get("node") == hips for c in a["channels"]):
            continue
        a["channels"] = [c for c in a["channels"] if not (c["target"].get("node") in clothes and c["target"]["path"] == "weights")]
        t, D = turns(g, rig, a)
        j = joints(rig, D)
        when, said = g.add(t, "SCALAR"), []
        for node, names in clothes.items():
            w = weights(names, j, at)
            a["samplers"].append(dict(input=when, output=g.add(w.ravel(), "SCALAR"), interpolation="LINEAR"))
            a["channels"].append(dict(sampler=len(a["samplers"]) - 1, target=dict(node=node, path="weights")))
            said += [f"{n[5:]} {w[:, k].max():.1f}" for k, n in enumerate(names) if w[:, k].max() > .25]
        used = sorted({c["sampler"] for c in a["channels"]})            # leave out the samplers of channels that went
        a["samplers"] = [a["samplers"][i] for i in used]
        for c in a["channels"]:
            c["sampler"] = used.index(c["sampler"])
        print(f"{a['name']:13}", ", ".join(said))
    pack(g)
    from retarget import tidy
    g.bin = tidy(g.j, g.bin)
    g.save(path)
    print("FOLDS", os.path.basename(path), round(os.path.getsize(path) / 2 ** 20, 1), "MB")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for p in sys.argv[1:]:
        main(p)
