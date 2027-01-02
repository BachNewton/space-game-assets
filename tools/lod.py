"""Makes the lighter versions of a model, for when it is far away, and compares them with the full one.

    python tools/lod.py <file or folder> ...            writes <name>_LOD1.glb, <name>_LOD2.glb, and _LOD3 for kinds that come in crowds, beside each model
    python tools/lod.py --compare <file or folder> ...  only compares what is there
    python tools/lod.py --view <file or folder> ...     shows ships and stations as a player sees them, 2 km and 20 km away from a slightly moving eye
    python tools/lod.py --holes <file or folder> ...    looks for holes in versions that are there, without drawing them (lod_holes.py), and writes into each what it found
    python tools/lod.py --missing [file or folder ...]  lists models that must have lighter versions and lack them, or whose versions are out of date or have holes
    options: more than two models are done on other computers (farm.py), and the files, pictures and numbers come back to the same places: --farm does that on GitHub's runners and --there on our other computer for any number, --here for none; --to <folder> writes there instead of beside the model; --new skips models whose versions are up to date; --at-once <n> runs (2); --more <n> gives them n times the triangles (1)

The rule is in universe-guide.md, "Lighter versions for a distance". A thing takes LOD1 when its longest side fills less than 30% of the screen's height,
LOD2 below 8% and LOD3 below 2%. lod_make.py says how they are made. What an engineer can count on in them:
  - Same origin, axes and scale. No markers and no collision: those are only in the full model.
  - One material, with its own small textures. Paint that the game may change (RECOLOR) keeps its material and its name, and so does a part that it may hide (SWITCH).
  - Parts whose movement shows at that size keep their name and their clips. Everything that stands still is one part, Body.
  - People keep the whole skeleton and no clips: the full model's clips play on them. LOD1 also keeps the face shapes.
  - LOD3 is one simple shape of 60 to 150 triangles (200 for a deposit) that stands still, people as in their Idle clip. Something flat is one card with its picture on each side.

The comparison draws both at the size where the version takes over, from seven sides and in the same light, and once halfway through the clips. It fails when the
outline, the color, the brightness or the lit windows differ more than LIMIT allows, and for people also when the hair does, by itself. Pictures and numbers go to downloads/lod/.
"""
import glob
import hashlib
import json
import math
import os
import re
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from check_set import KIND, load, values  # noqa: E402

ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "downloads", "lod")
HEIGHT, SCREEN = 1440, {1: .30, 2: .08, 3: .02}                        # pixels of the screen, and how much of them a thing fills when a version takes over
SHARE, LEAST = (.25, .03), (600, 400)                                  # triangles against the full model; fewer than LEAST saves nothing worth having
IS_LOD = re.compile(r"_LOD\d\.glb$")
HIDDEN = re.compile(r"^(Collision|Trigger|Icosphere|Helper_|BayField_|AirlockPlug_|Shield|Near_)|_Light_Unsafe|LOD[1-9]")      # never part of the picture
EMPTY = re.compile(r"invisible", re.I)                                 # materials that draw nothing
RECOLOR = re.compile(r"^(Livery|Drive_Light)")
SWITCH = re.compile(r"^(Emblem|Piece_)")
# what must have lighter versions. Those with pictures come in crowds; those that stand upright are only seen from around.
NEED = "ship, damaged ship, wreck, small craft, station, civilian ship, cargo unit, torpedo, satellite, beacon, derelict, asteroid, debris, person, spacesuit, helper, animal, plant, building, container, deposit, loose piece".split(", ")
CROWDS, UPRIGHT = "asteroid debris person helper animal plant building container deposit".split(), "person helper animal plant building".split()
OTHER = {"world": "smaller pictures instead of fewer triangles", "city": "lighter copies inside its own file", "people kit": "lighter parts for the whole wardrobe"}      # this tool doesn't make them
# how far a version may be from the full model. outline: pixels its edge is off, on average. area: the share of it drawn too much or too little.
# color: levels of 255, looked at a few pixels at a time. bright, glow: how much lighter or darker, over all sides together.
ROCK = 1500                                                            # triangles to aim for in LOD2 of a rock in layers, whose outline is all notches. What closes its holes comes on top: about 5,000 in all at most
PATCH = 20                                                             # of 255: so far off, hair counts as gone
MORE = 4                                                               # a version that fails may have this many times the triangles of SHARE
MOST = {1: 40, 2: 10}                                                  # square pixels of holes from the worst side, as lod_holes.py counts them
HOLED = "with holes that one can see"
LIMIT = {1: dict(outline=1.0, area=.05, color=8, bright=.06, glow=.15, hair=.08, hair_color=6), 2: dict(outline=1.0, area=.08, color=14, bright=.10, glow=.20, hair=.12, hair_color=8), 3: dict(outline=1.0, area=.15, color=14, bright=.25, glow=.35)}


def matrix(n):
    if "matrix" in n:
        return np.array(n["matrix"], float).reshape(4, 4).T
    x, y, z, w = n.get("rotation", (0, 0, 0, 1))
    m = np.eye(4)
    m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                          [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * n.get("scale", (1, 1, 1))
    m[:3, 3] = n.get("translation", (0, 0, 0))
    return m


def rel(path):
    return os.path.relpath(os.path.abspath(path), ROOT).replace("\\", "/")


def kind_of(path):
    """What a model is, as far as lighter versions go. None: it needs none."""
    from clips import kind_of as by_clips
    r = rel(path)
    if IS_LOD.search(r) or not r.endswith(".glb"):
        return None
    top, _, place = os.path.dirname(r).partition("/")
    f = os.path.basename(r)[:-4]
    if place.startswith("people-kit"):
        return "people kit" if f.endswith("_kit") else None
    for where, kind in (("effects", "torpedo" if f == "torpedo" else None), ("asteroids", "asteroid"), ("debris", "debris"), ("home-system/bodies", "world"), ("capital", "city"),
                        ("deposits", "deposit"), ("materials", "loose piece" if f.endswith("_pieces") else None), ("animals", "animal"), ("plants", "plant"), ("buildings", "building")):
        if place == where or place.startswith(where + "/"):
            return kind
    if f == "cargo_unit":
        return "cargo unit"
    kind = by_clips(path)
    return kind if kind in NEED else None


def levels(kind):
    return (1, 2, 3) if kind in CROWDS else (1, 2)


def beside(path, level, to=None):
    return os.path.join(to or os.path.dirname(path), os.path.basename(path)[:-4] + f"_LOD{level}.glb")


def stamp(path):
    """A short number for everything about a model that its lighter versions show: shapes, paint, skeleton and movement. Markers, collision and lamps don't count."""
    j, blob = load(path)
    nodes, parent = j["nodes"], {c: i for i, n in enumerate(j["nodes"]) for c in n.get("children", [])}
    short = lambda *parts: hashlib.md5(b"|".join(x if isinstance(x, bytes) else json.dumps(x, sort_keys=True).encode() for x in parts)).hexdigest()

    def raw(i):
        a = j["accessors"][i]
        views = [(a["bufferView"], a.get("byteOffset", 0), a["count"])] if "bufferView" in a else []
        if "sparse" in a:
            views += [(a["sparse"][k]["bufferView"], a["sparse"][k].get("byteOffset", 0), a["sparse"]["count"]) for k in ("indices", "values")]
        cut = [values(j, blob, i).tobytes()] if len(views) == 1 and "byteStride" in j["bufferViews"][views[0][0]] else []
        if not cut:
            size = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}[a["componentType"]] * {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
            for k, (v, at, count) in enumerate(views):
                v = j["bufferViews"][v]
                wide = size if k != 1 or "bufferView" not in a else {5121: 1, 5123: 2, 5125: 4}[a["sparse"]["indices"]["componentType"]]
                cut.append(blob[v.get("byteOffset", 0) + at:][:wide * count])
        return short([a["type"], a["componentType"], a["count"]], *cut)

    def image(i):
        x = j["textures"][i]
        v = j["bufferViews"][j["images"][x["source"] if "source" in x else x["extensions"]["EXT_texture_webp"]["source"]]["bufferView"]]
        return short(blob[v.get("byteOffset", 0):][:v["byteLength"]])

    def paint(x):
        """A material without what doesn't show, and with each picture itself in place of its number."""
        if isinstance(x, dict):
            return {k: image(v) if k == "index" else paint(v) for k, v in x.items() if k != "extras"}
        return [paint(v) for v in x] if isinstance(x, list) else x
    look = [short(paint(m)) for m in j.get("materials", [])]
    drawn, moved, skins = [], set(), set()
    for i, n in enumerate(nodes):
        parts = [p for p in j["meshes"][n["mesh"]]["primitives"] if not EMPTY.search(j["materials"][p["material"]].get("name", "") if "material" in p else "")] if "mesh" in n else []
        if not parts or HIDDEN.search(n.get("name", "")):
            continue
        line = [i]
        while line[-1] in parent:
            line.append(parent[line[-1]])
        moved.update(line)
        if "skin" in n:
            skins.add(n["skin"])
            moved.update(j["skins"][n["skin"]]["joints"])
        drawn.append(short([[nodes[k].get("name")] + [nodes[k].get(w) for w in ("matrix", "translation", "rotation", "scale")] for k in line],
                           *[short({k: raw(v) for k, v in p["attributes"].items()}, raw(p["indices"]) if "indices" in p else 0, look[p["material"]] if "material" in p else 0, [{k: raw(v) for k, v in g.items()} for g in p.get("targets", [])]) for p in parts]))
    for s in skins:
        drawn.append(short([[nodes[k].get(w) for w in ("name", "translation", "rotation", "scale")] for k in j["skins"][s]["joints"]], raw(j["skins"][s]["inverseBindMatrices"])))
    for a in j.get("animations", []):
        for c in a["channels"]:
            if c["target"].get("node") in moved:
                s = a["samplers"][c["sampler"]]
                drawn.append(short([a.get("name"), nodes[c["target"]["node"]].get("name"), c["target"]["path"], s.get("interpolation", "LINEAR")], raw(s["input"]), raw(s["output"])))
    return short(sorted(drawn))[:12]


def made_from(path):
    return read_note(path, "lighter_version_of")


def note(path, key, value):
    """Writes something about a version into its file."""
    from zfight import save
    j, blob = load(path)
    j["asset"].setdefault("extras", {})[key] = value
    save(path, j, blob)


def read_note(path, key):
    with open(path, "rb") as f:
        f.read(12)
        return json.loads(f.read(struct.unpack("<II", f.read(8))[0])).get("asset", {}).get("extras", {}).get(key)


def look_for_holes(full, to=None):
    """{level: square pixels of holes from the worst side}, for the versions that are close enough to look into."""
    from lod_holes import holes, surface
    there = [k for k in (1, 2) if os.path.exists(beside(full, k, to))]
    whole, out = surface(full) if there else None, {}
    for k in there:
        out[k] = round(holes(whole, surface(beside(full, k, to)), SCREEN[k] * HEIGHT, kind_of(full) == "deposit")[0], 1)
        note(beside(full, k, to), "holes", out[k])
    return out


def find(args):
    out = []
    for a in args or [ROOT]:
        out += sorted(glob.glob(os.path.join(a, "**", "*.glb"), recursive=True)) if os.path.isdir(a) else [a]
    skip = re.compile(r"(^|/)(downloads|tools|parts|clothes|officer-base|raw)/")
    return [os.path.abspath(f) for f in dict.fromkeys(out) if not IS_LOD.search(f) and (f in args or not skip.search(rel(f)))]


def missing(files, to=None):
    """{model: what is wrong with its lighter versions}"""
    out = {}
    for f in files:
        kind = kind_of(f)
        if kind in NEED:
            lack = [k for k in levels(kind) if not os.path.exists(beside(f, k, to))]
            if lack:
                out[f] = kind, "without " + ", ".join(f"LOD{k}" for k in lack)
            elif {made_from(beside(f, k, to)) for k in levels(kind)} != {stamp(f)}:
                out[f] = kind, "changed since lighter versions were made, or made by hand"
            else:
                seen = {k: read_note(beside(f, k, to), "holes") for k in levels(kind) if k in MOST}
                if any(n is None for n in seen.values()):
                    out[f] = kind, "never checked for holes (--holes)"
                elif any(n > MOST[k] for k, n in seen.items()):
                    out[f] = kind, HOLED
    return out


def warn(files=None):
    """Says what still lacks lighter versions. Only a warning, until every kind has them."""
    gone = missing(files if files is not None else find([]))
    by = {}
    for f, (kind, what) in gone.items():
        by.setdefault((kind, what), []).append(rel(f))
    for (kind, what), fs in sorted(by.items()):
        print(f"LIGHTER VERSIONS: {len(fs)} {kind}{'' if kind == 'debris' or len(fs) == 1 else 'es' if kind == 'torpedo' else 's'} {what}: " + ", ".join(fs[:4]) + (f" and {len(fs) - 4} more" if len(fs) > 4 else ""))
    if gone:
        print(f"LIGHTER VERSIONS: run python tools/lod.py on these {len(gone)}, once their design is settled. Only holes stop publishing.")
    return gone


# ---------------------------------------------------------------- writing a .glb
class Writer:
    def __init__(self):
        self.j = dict(asset=dict(version="2.0", generator="space-game-assets tools/lod.py"), scene=0, scenes=[dict(nodes=[])], nodes=[], meshes=[], materials=[], accessors=[], bufferViews=[], buffers=[{}])
        self.blob = bytearray()

    def view(self, raw, **more):
        self.blob += b"\0" * (-len(self.blob) % 4)
        self.j["bufferViews"].append(dict(buffer=0, byteOffset=len(self.blob), byteLength=len(raw), **more))
        self.blob += raw
        return len(self.j["bufferViews"]) - 1

    def add(self, a, kind, target=None, box=False):
        a = np.ascontiguousarray(a)
        code = {v: k for k, v in KIND.items()}[a.dtype.str if a.dtype.itemsize > 1 else a.dtype.str[1:]]
        d = dict(bufferView=self.view(a.tobytes(), **(dict(target=target) if target else {})), componentType=code, count=len(a), type=kind)
        if box:
            d["min"], d["max"] = (np.atleast_1d(x).astype(float).tolist() for x in (a.min(0), a.max(0)))
        self.j["accessors"].append(d)
        return len(self.j["accessors"]) - 1

    def shape(self, D):
        """A face shape: only the points that it moves."""
        on = np.nonzero(np.abs(D).max(1) > 1e-6)[0]
        d = dict(componentType=5126, count=len(D), type="VEC3", min=np.minimum(D.min(0), 0).astype(float).tolist(), max=np.maximum(D.max(0), 0).astype(float).tolist())
        if len(on) * 1.4 > len(D):
            return self.add(D.astype("<f4"), "VEC3", 34962, True)
        if not len(on):
            on = np.array([0])
        d["sparse"] = dict(count=len(on), indices=dict(bufferView=self.view(on.astype("<u4").tobytes()), componentType=5125), values=dict(bufferView=self.view(D[on].astype("<f4").tobytes())))
        self.j["accessors"].append(d)
        return len(self.j["accessors"]) - 1

    def picture(self, a, jpeg):
        import io

        from PIL import Image
        a = np.clip(np.round(a * 255), 0, 255).astype(np.uint8)
        raw = io.BytesIO()
        im = Image.fromarray(a if a.shape[2] > 1 else a[..., 0])
        im.save(raw, "JPEG", quality=90, subsampling=0) if jpeg else im.save(raw, "PNG", optimize=True)
        self.j.setdefault("images", []).append(dict(mimeType="image/jpeg" if jpeg else "image/png", bufferView=self.view(raw.getvalue())))
        self.j.setdefault("samplers", [dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)])
        self.j.setdefault("textures", []).append(dict(source=len(self.j["images"]) - 1, sampler=0))
        return len(self.j["textures"]) - 1

    def save(self, path):
        j = {k: v for k, v in self.j.items() if v != []}
        self.blob += b"\0" * (-len(self.blob) % 4)
        j["buffers"] = [dict(byteLength=len(self.blob))]
        t = json.dumps(j, separators=(",", ":"), ensure_ascii=False).encode()
        t += b" " * (-len(t) % 4)
        with open(path + ".part", "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(t) + len(self.blob)) + struct.pack("<II", len(t), 0x4E4F534A) + t + struct.pack("<II", len(self.blob), 0x004E4942) + self.blob)
        os.replace(path + ".part", path)


to_srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055)


def pack(full, npz, level, path):
    """Puts a lighter mesh into a .glb of its own, with the nodes, bones and clips it needs from the full model."""
    d, (src, blob), w = np.load(npz), load(full), Writer()
    nodes, stem = src["nodes"], os.path.basename(path)[:-4]
    w.j["asset"]["extras"] = dict(lighter_version_of=stamp(full))
    parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
    skin = src["skins"][0] if src.get("skins") and level < 3 else None
    G, slot, C, special = d["G"], d["slot"], d["C"], d["special"]
    # materials
    R = d["map_base"].shape[0]
    jpeg = R > 128
    base = to_srgb(d["map_base"])
    tex = dict(base=w.picture(np.dstack([base, d["map_alpha"]]) if "map_alpha" in d else base, jpeg and "map_alpha" not in d), orm=w.picture(d["map_orm"], jpeg),
               normal=w.picture(d["map_normal"] * .5 + .5, jpeg))
    if "map_glow" in d:
        tex["glow"] = w.picture(to_srgb(d["map_glow"]), jpeg)
    two = level < 3 and bool(d["two"])
    known = {}

    def material(s, c):
        full_mat = src["materials"][special[s]] if special[s] >= 0 else None
        if full_mat and "plain" in d and special[s] in d["plain"]:     # a lamp made by itself: as in the full model
            if full_mat["name"] not in known:
                w.j["extensionsUsed"] = sorted({*w.j.get("extensionsUsed", []), *full_mat.get("extensions", {})})
                known[full_mat["name"]] = len(w.j["materials"])
                w.j["materials"].append({k: v for k, v in full_mat.items() if "Texture" not in k and k != "doubleSided"})
            return known[full_mat["name"]]
        coat = (full_mat or {}).get("extensions", {}).get("KHR_materials_clearcoat")
        name_of = full_mat
        if coat and not RECOLOR.match(full_mat["name"]):               # paint of its own, under the lacquer of the full model
            full_mat = None
        mode = ("MASK" if "map_alpha" in d and level == 3 else None) if c < 0 else src["materials"][c].get("alphaMode")
        name = full_mat["name"] if full_mat else stem + ("" if c < 0 else "_Clear" if mode == "BLEND" else "_Cutout") + ("_Lacquer" if coat else "")
        if name not in known:
            m = dict(name=name, pbrMetallicRoughness=dict(baseColorTexture=dict(index=tex["base"]), metallicRoughnessTexture=dict(index=tex["orm"])), normalTexture=dict(index=tex["normal"]))
            if d["ao"]:
                m["occlusionTexture"] = dict(index=tex["orm"])
            if two:
                m["doubleSided"] = True
            if mode:
                m["alphaMode"] = mode
            strength = float(d["glow_top"])
            if full_mat:
                m["pbrMetallicRoughness"]["baseColorFactor"] = full_mat.get("pbrMetallicRoughness", {}).get("baseColorFactor", [1, 1, 1, 1])
                if max(full_mat.get("emissiveFactor", [0])) > 0:
                    strength = full_mat.get("extensions", {}).get("KHR_materials_emissive_strength", {}).get("emissiveStrength", 1)
                    m["emissiveFactor"] = full_mat["emissiveFactor"]
            if "glow" in tex:
                m.setdefault("emissiveFactor", [1, 1, 1])
                m["emissiveTexture"] = dict(index=tex["glow"])
                m["extensions"] = dict(KHR_materials_emissive_strength=dict(emissiveStrength=strength))
            shine = (full_mat or src["materials"][c] if c >= 0 or full_mat else {}).get("extensions", {}).get("KHR_materials_specular", {}).get("specularFactor")
            if shine is not None:                                      # hair that reflects like plastic looks grey
                m.setdefault("extensions", {})["KHR_materials_specular"] = dict(specularFactor=shine)
            if coat:
                more = {k: v for k, v in name_of["extensions"].items() if k in ("KHR_materials_clearcoat", "KHR_materials_specular")}
                m.setdefault("extensions", {}).update({k: {a: b for a, b in v.items() if "Texture" not in a} for k, v in more.items()})
            w.j["extensionsUsed"] = sorted({*w.j.get("extensionsUsed", []), *m.get("extensions", {})})
            if not w.j["extensionsUsed"]:
                del w.j["extensionsUsed"]
            known[name] = len(w.j["materials"])
            w.j["materials"].append(m)
        return known[name]
    mat = np.zeros(len(G), int)
    for s, c in {(int(s), int(c)) for s, c in zip(slot, C)}:
        mat[(slot == s) & (C == c)] = material(s, c)
    # nodes: whatever carries a part that still moves, up to the top; or the whole skeleton
    want, roots = set(), src["scenes"][src.get("scene", 0)]["nodes"]
    for i in [int(g) for g in np.unique(G) if g >= 0] + (list(skin["joints"]) if skin else []) + [roots[0]]:
        while i is not None:
            want.add(i)
            i = parent.get(i)
    want = sorted(want)
    new = {i: k for k, i in enumerate(want)}
    for i in want:
        n = {k: v for k, v in nodes[i].items() if k in ("name", "translation", "rotation", "scale", "matrix")}
        kids = [new[c] for c in nodes[i].get("children", []) if c in new]
        w.j["nodes"].append(dict(n, **(dict(children=kids) if kids else {})))
    w.j["scenes"][0]["nodes"] = [new[r] for r in want if r not in parent]
    V, N, UV = d["V"], d["N"], d["UV"].copy()
    UV[..., 1] = 1 - UV[..., 1]
    for g in np.unique(G):
        here, prims = G == g, []
        names = None
        for k in np.unique(mat[here]):
            s = here & (mat == k)
            row = np.concatenate([V[s], N[s], UV[s]], 2).reshape(-1, 8).astype("<f4")
            _, first, inv = np.unique(row, axis=0, return_index=True, return_inverse=True)
            row = row[first]
            nn = row[:, 3:6] / np.maximum(np.linalg.norm(row[:, 3:6], axis=1, keepdims=True), 1e-9)
            at = dict(POSITION=w.add(row[:, :3], "VEC3", 34962, True), NORMAL=w.add(nn.astype("<f4"), "VEC3", 34962), TEXCOORD_0=w.add(row[:, 6:], "VEC2", 34962))
            if skin:
                at["JOINTS_0"] = w.add(d["J"][s].reshape(-1, 4)[first].astype("<u2"), "VEC4", 34962)
                x = d["W"][s].reshape(-1, 4)[first].astype("<f4")
                at["WEIGHTS_0"] = w.add(x / x.sum(1, keepdims=True), "VEC4", 34962)
            p = dict(attributes=at, indices=w.add(inv.ravel().astype("<u2" if len(row) < 65535 else "<u4"), "SCALAR", 34963), material=int(k))
            if skin and f"morph_{g}" in d:
                p["targets"] = [dict(POSITION=w.shape(t[s].reshape(-1, 3)[first])) for t in d[f"morph_{g}"]]
                names = src["meshes"][nodes[int(g)]["mesh"]].get("extras", {}).get("targetNames")
            prims.append(p)
        mesh = dict(primitives=prims, name=stem if g < 0 else nodes[int(g)].get("name", stem))
        if names:
            mesh["extras"] = dict(targetNames=names)
            mesh["weights"] = [0] * len(names)
        w.j["meshes"].append(mesh)
        if g >= 0:
            w.j["nodes"][new[int(g)]]["mesh"] = len(w.j["meshes"]) - 1
            if skin:
                w.j["nodes"][new[int(g)]]["skin"] = 0
            continue
        taken = {n.get("name") for n in nodes}
        n = dict(name="Body" if "Body" not in taken else "Body_Still", mesh=len(w.j["meshes"]) - 1)
        top = w.j["nodes"][new[roots[0]]]
        if skin:
            n["skin"] = 0
        back = np.linalg.inv(matrix(top))
        if not skin and np.abs(back - np.eye(4)).max() > 1e-9:
            n["matrix"] = back.T.ravel().tolist()
        w.j["nodes"].append(n)
        top.setdefault("children", []).append(len(w.j["nodes"]) - 1)
    if skin:
        ibm = values(src, blob, skin["inverseBindMatrices"]).astype("<f4")
        w.j["skins"] = [dict(joints=[new[i] for i in skin["joints"]], inverseBindMatrices=w.add(ibm, "MAT4"), **(dict(skeleton=new[skin["skeleton"]]) if skin.get("skeleton") in new else {}))]
    # clips, for what is left of them
    times = {}
    for a in src.get("animations", []) if level < 3 and not skin else []:
        b = dict(name=a["name"], channels=[], samplers=[])
        for c in a["channels"]:
            i, s = c["target"]["node"], a["samplers"][c["sampler"]]
            if i not in new or c["target"]["path"] == "weights":
                continue
            if s["input"] not in times:
                times[s["input"]] = w.add(values(src, blob, s["input"]).ravel().astype("<f4"), "SCALAR", box=True)
            out = values(src, blob, s["output"]).astype("<f4")
            b["channels"].append(dict(sampler=len(b["samplers"]), target=dict(node=new[i], path=c["target"]["path"])))
            b["samplers"].append(dict(input=times[s["input"]], output=w.add(out, "VEC4" if out.shape[1] == 4 else "VEC3"), interpolation=s.get("interpolation", "LINEAR")))
        if b["channels"]:
            w.j.setdefault("animations", []).append(b)
    w.save(path)


# ---------------------------------------------------------------- comparing
def still(path, to, moved):
    """A copy without clips that draws only what a player sees. It stands at rest, halfway through its clips (True), or at the start of the one named."""
    j, blob = load(path)
    for a in j.pop("animations", []) if moved else [j.pop("animations", None)] and []:
        end = max(float(j["accessors"][s["input"]]["max"][0]) for s in a["samplers"])
        for c in a["channels"]:
            s, p = a["samplers"][c["sampler"]], c["target"]["path"]
            if p != "weights" and (a["name"] == moved if isinstance(moved, str) else a["name"] not in ("Hit", "Fall")):
                T, V = values(j, blob, s["input"]).ravel(), values(j, blob, s["output"])
                n = j["nodes"][c["target"]["node"]]
                n.pop("matrix", None)
                n[p] = V[0 if isinstance(moved, str) else int(np.abs(T - end * .5).argmin())].astype(float).tolist()
    for n in j["nodes"]:
        if HIDDEN.search(n.get("name", "")):
            n.pop("mesh", None)
            n.pop("skin", None)
    for m in j.get("materials", []):
        if EMPTY.search(m.get("name", "")):
            m["alphaMode"] = "BLEND"
            m.setdefault("pbrMetallicRoughness", {})["baseColorFactor"] = [0, 0, 0, 0]
    t = json.dumps(j).encode()
    t += b" " * (-len(t) % 4)
    blob = bytes(blob) + b"\0" * (-len(blob) % 4)
    with open(to, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(t) + len(blob)) + struct.pack("<II", len(t), 0x4E4F534A) + t + struct.pack("<II", len(blob), 0x004E4942) + blob)


def extent(path):
    """Longest side of what is drawn, its middle, and the strongest light in it."""
    j, blob = load(path)
    parent = {c: i for i, n in enumerate(j["nodes"]) for c in n.get("children", [])}
    lo, hi = np.full(3, 1e30), np.full(3, -1e30)
    for i, n in enumerate(j["nodes"]):
        if "mesh" not in n or HIDDEN.search(n.get("name", "")):
            continue
        m, k = matrix(n), i
        while k in parent:
            k = parent[k]
            m = matrix(j["nodes"][k]) @ m
        if "skin" in n:                                                # a bound skin stands where its bones put it
            b = j["skins"][n["skin"]]
            k = b["joints"][0]
            m = matrix(j["nodes"][k])
            while k in parent:
                k = parent[k]
                m = matrix(j["nodes"][k]) @ m
            m = m @ values(j, blob, b["inverseBindMatrices"])[0].reshape(4, 4).T
        if abs(np.linalg.det(m[:3, :3])) < 1e-15:
            continue
        for p in j["meshes"][n["mesh"]]["primitives"]:
            if not EMPTY.search(j["materials"][p["material"]].get("name", "") if "material" in p else ""):
                P = values(j, blob, p["attributes"]["POSITION"]) @ m[:3, :3].T + m[:3, 3]
                lo, hi = np.minimum(lo, P.min(0)), np.maximum(hi, P.max(0))
    light = [max(m.get("emissiveFactor", [0])) * m.get("extensions", {}).get("KHR_materials_emissive_strength", {}).get("emissiveStrength", 1) for m in j.get("materials", [])]
    return float((hi - lo).max()), ((lo + hi) / 2).tolist(), float(np.linalg.norm(hi - lo)), max(light + [0])


VIEWS = {"three quarters": (30, 20), "front": (0, 0), "side": (90, 0), "top": (0, 89), "behind and below": (205, -30), "behind and above": (140, 45), "low": (-50, -12)}


def soft(x):
    p = np.pad(x, ((1, 1), (1, 1), (0, 0)), "edge")
    return sum(p[1 + y:p.shape[0] - 1 + y, 1 + z:p.shape[1] - 1 + z] for y in (-1, 0, 1) for z in (-1, 0, 1)) / 9


def measure(a, b):
    """Full model against lighter version, both as RGBA from 0 to 1."""
    fa, la = a[..., 3], b[..., 3]
    gy, gx = np.gradient(np.pad(fa, 1))
    edge = max(np.hypot(gx, gy).sum(), 1)
    bg = np.array([.20, .21, .23])                                     # seen against a dim sky, so that an edge counts as little as it shows
    A, B = (x[..., :3] * x[..., 3:] + bg * (1 - x[..., 3:]) for x in (a, b))

    on = np.maximum(fa, la)
    lum = lambda x: float(((x[..., :3] @ (.2126, .7152, .0722)) * x[..., 3]).sum())
    return dict(outline=float(np.abs(fa - la).sum() / edge), area=float(la.sum() / max(fa.sum(), 1e-9) - 1), color=float((np.abs(soft(A) - soft(B)).mean(2) * on).sum() / max(on.sum(), 1e-9) * 255),
                full=lum(a), light=lum(b), full_area=float(fa.sum()), light_area=float(la.sum()))


def judge(folder, level, glow):
    """Numbers over all sides, and what is wrong with them."""
    from PIL import Image
    read = lambda n: np.asarray(Image.open(os.path.join(folder, n)).convert("RGBA"), float) / 255
    all_ = [measure(read(f"{level}_{v}_full.png"), read(f"{level}_{v}_light.png")) for v in range(len(VIEWS) + os.path.exists(os.path.join(folder, f"{level}_{len(VIEWS)}_full.png")))]
    out = dict(outline=float(np.mean([m["outline"] for m in all_])), area=sum(m["light_area"] for m in all_) / sum(m["full_area"] for m in all_) - 1,
               color=float(np.mean([m["color"] for m in all_])), bright=sum(m["light"] for m in all_) / max(sum(m["full"] for m in all_), 1e-9) - 1, worst_outline=max(m["outline"] for m in all_), outlines=[round(m["outline"], 2) for m in all_], areas=[round(m["area"], 3) for m in all_])
    if glow:
        g = [(read(f"{level}_{v}_full_glow.png"), read(f"{level}_{v}_light_glow.png")) for v in range(len(VIEWS))]
        lin = lambda x: float(((np.where(x[..., :3] <= .04045, x[..., :3] / 12.92, ((x[..., :3] + .055) / 1.055) ** 2.4) @ (.2126, .7152, .0722)) * x[..., 3]).sum())
        a, b = sum(lin(x) for x, _ in g), sum(lin(x) for _, x in g)
        out["glow"] = b / a - 1 if a > 1e-4 * len(g) else 0.0
    if os.path.exists(os.path.join(folder, f"{level}_0_full_hair.png")):       # where the full model shows hair: how much of it looks otherwise now, and how far the whole is off
        full = lost = 0
        off, sums = [], np.zeros((2, 3))
        for v in range(len(VIEWS)):
            f = read(f"{level}_{v}_full_hair.png")
            f = f[..., 0] * f[..., 3]
            if f.sum() > 4:
                a, b = (x[..., :3] * x[..., 3:] + .22 * (1 - x[..., 3:]) for x in (read(f"{level}_{v}_{who}.png") for who in ("full", "light")))
                full, lost = full + f.sum(), lost + (f * (np.abs(soft(a) - soft(b)).max(2) * 255 > PATCH)).sum()
                sums += [(np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4) * f[..., None]).sum((0, 1)) for x in (a, b)]
                off.append(np.abs(((a - b) * f[..., None]).sum((0, 1)) / f.sum()).max() * 255)
        if off:
            out.update(hair=float(-lost / full), hair_color=float(np.mean(off)), hair_tint=(sums[0] / sums[1]).round(3).tolist())
    return out


def brighten(path, by):
    """Sets the light a version gives off: its strength times by."""
    from zfight import save
    j, blob = load(path)
    for m in j["materials"]:
        s = m.get("extensions", {}).get("KHR_materials_emissive_strength")
        if s:
            s["emissiveStrength"] = round(s["emissiveStrength"] * by, 4)
    save(path, j, blob)


def letters(size):
    from PIL import ImageFont
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:                                                    # no Windows
        return ImageFont.load_default(size)


def sheet(folder, name, lv, notes, path, counts):
    """Side by side: the full model and each version, as large as they are on the screen, or several times larger when that is tiny."""
    from PIL import Image, ImageDraw
    font, big = (letters(s) for s in (19, 26))
    cell, show = 440, [0, 4]
    im = Image.new("RGB", (cell * 4 + 50, 60 + len(lv) * (cell + 64)), (38, 40, 45))
    d = ImageDraw.Draw(im)
    d.text((14, 14), name, (255, 255, 255), big)
    for r, k in enumerate(lv):
        y = 60 + r * (cell + 64)
        d.text((14, y + 4), notes[k], (255, 150, 120) if "FAILS" in notes[k] else (200, 225, 200), font)
        for c, (v, who) in enumerate([(v, w) for v in show for w in ("full", "light")]):
            both = [Image.open(os.path.join(folder, f"{k}_{v}_{w}.png")).convert("RGBA") for w in ("full", "light")]
            a = both[who == "light"]
            x0, y0, x1, y1 = (f(z) for f, z in zip((min, min, max, max), zip(*[b.getchannel("A").getbbox() or (0, 0, *b.size) for b in both])))
            half = max(x1 - x0, y1 - y0) * .53 + 1
            a = a.crop([round(z) for z in ((x0 + x1) / 2 - half, (y0 + y1) / 2 - half, (x0 + x1) / 2 + half, (y0 + y1) / 2 + half)])
            s = cell / max(a.size)
            bg = Image.new("RGBA", a.size, (51, 54, 59, 255))
            a = Image.alpha_composite(bg, a).resize((round(a.size[0] * s), round(a.size[1] * s)), Image.NEAREST if s > 1.5 else Image.LANCZOS)
            im.paste(a.convert("RGB"), (10 + c * (cell + 10), y + 54))
            d.text((14 + c * (cell + 10), y + 30), f"{'full model' if who == 'full' else f'LOD{k}'}, {counts[0 if who == 'full' else k]:,} triangles" + (f", enlarged {s:.0f} times" if s > 1.5 else ""), (235, 235, 235), font)
    im.save(path, quality=90)


def triangles(path):
    j, _ = load(path)
    count = [sum(j["accessors"][p["indices"]]["count"] if "indices" in p else j["accessors"][p["attributes"]["POSITION"]]["count"] for p in m["primitives"]
                 if not EMPTY.search(j["materials"][p["material"]].get("name", "") if "material" in p else "")) // 3 for m in j["meshes"]]
    return sum(count[n["mesh"]] for n in j["nodes"] if "mesh" in n and not HIDDEN.search(n.get("name", "")))


def weight(path):
    """What drawing a model takes: triangles, draw calls, and the bytes its textures fill on the graphics card, at 4 per pixel with their smaller copies."""
    import io

    from PIL import Image
    j, blob = load(path)
    shown = [n["mesh"] for n in j["nodes"] if "mesh" in n and not HIDDEN.search(n.get("name", ""))]
    parts = [p for k in shown for p in j["meshes"][k]["primitives"] if not EMPTY.search(j["materials"][p["material"]].get("name", "") if "material" in p else "")]
    size = 0
    for im in j.get("images", []):
        v = j["bufferViews"][im["bufferView"]]
        wide, high = Image.open(io.BytesIO(blob[v.get("byteOffset", 0):][:v["byteLength"]])).size
        size += wide * high * 16 // 3
    return dict(triangles=triangles(path), draws=len(parts), textures=size)


def blender(script, jobs, tmp, *how):
    """Runs one of our two scripts inside Blender. -v shows what it says."""
    f = tempfile.mktemp(os.path.basename(script) + ".json", dir=tmp)
    json.dump(jobs, open(f, "w"))
    r = subprocess.run([sys.executable, os.path.join(HERE, "run_blender.py"), *how, os.path.join(HERE, script), f], capture_output=True, text=True, encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONUTF8="1"))
    said = [x for x in (r.stdout + r.stderr).splitlines() if x.startswith(("LOD", "Traceback", "  File")) or "Error" in x]
    if "-v" in sys.argv or any("FAILED" in x or "Traceback" in x for x in said):
        print("\n".join(said), flush=True)


def make(files, at, to, tmp, more, deep=(), extra={}, lamps=(), tint={}):
    """Writes the lighter versions of one lot of models. Returns those that could not be made."""
    from zfight import fix as part                                     # here, because Blender's own Python can't load it
    blender("lod_make.py", [dict(full=f, out=at[f], share=SHARE, least=(LEAST[0], ROCK) if kind_of(f) == "deposit" else LEAST, more=extra.get(f, (more, more)), rock=kind_of(f) == "deposit", deep=f in deep, lamps=f in lamps, relight=kind_of(f) in ("ship", "station", "small craft"), tint=tint.get(f), far=kind_of(f) in CROWDS, upright=kind_of(f) in UPRIGHT) for f in files], tmp, "--shape")
    for f in files:
        if os.path.exists(at[f] + ".json"):
            for k in levels(kind_of(f)):
                pack(f, f"{at[f]}_{k}.npz", k, beside(f, k, to))
                if k < 3:
                    part(beside(f, k, to))                             # no two paints at the same depth
    return {f: ["could not be made"] for f in files if not os.path.exists(at[f] + ".json")}


def add_to_report(to, new):
    there = os.path.join(to or OUT, "report.json")
    os.makedirs(to or OUT, exist_ok=True)
    all_ = json.load(open(there, encoding="utf-8")) if os.path.exists(there) else {}
    json.dump({**all_, **new}, open(there, "w", encoding="utf-8"), indent=1)


def work_there(files, to, more, *how):
    """The same as work(), or as look_for_holes() for all of them with how = --holes, with one job for each model on GitHub's runners. They have no graphics card: EEVEE draws by processor there, with the same
    outlines and with colors that are off by half a level of 255 at most, measured on three models."""
    import farm
    there, only_holes = bool(how), "--holes" in how                    # are there versions already
    pictures, made = "downloads/lod/pictures/", lambda f: {rel(beside(f, k)): beside(f, k, to) for k in levels(kind_of(f))}
    picture = lambda f: rel(f)[:-4].replace("/", "__") + ".jpg"
    with tempfile.TemporaryDirectory(prefix="lod_") as tmp:
        def wrong(i, new):
            for path, x in new.items():
                if path.endswith(".glb"):
                    if not triangles(x):
                        return "an empty version"
                    if made_from(x) != stamp(files[i]):
                        return "the model changed here in the meantime"
        jobs = [dict(script="tools/lod.py", args=["--there", "--more", more, *how, rel(f)], files={rel(f): f, **(made(f) if there else {})}, cost=triangles(f) + 20000,
                     out={**made(f), **({} if only_holes else {"downloads/lod/report.json": os.path.join(tmp, f"{i}.json"), pictures + picture(f): os.path.join(to or OUT, "pictures", picture(f))})}) for i, f in enumerate(files)]
        bad = {files[i]: [what] for i, what in farm.run("lighter", jobs, wrong, long=len(jobs) > 12).items()}
        for i, f in enumerate(files):
            if f not in bad and only_holes:
                much = {k: read_note(beside(f, k, to), "holes") for k in MOST}
                if any(n > MOST[k] for k, n in much.items()):
                    bad[f] = [f"LOD{k} holes of {n:.0f} square pixels" for k, n in much.items() if n > MOST[k]]
            elif f not in bad:
                new = json.load(open(os.path.join(tmp, f"{i}.json"), encoding="utf-8"))
                add_to_report(to, new)
                x = new[rel(f)]
                if x["fails"]:
                    bad[f] = x["fails"]
                print("FAIL" if x["fails"] else "OK  ", rel(f), "triangles", " > ".join(f"{v['triangles']:,}" for v in [x, *x["versions"].values()]), "; ".join(x["fails"]), flush=True)
    return bad


def work(files, to, compare_only, n, more=1, deep=(), extra={}, lamps=frozenset(), tint={}):
    """All models, from start to finish: made in short lots, n at once, then drawn in one run. Those that fail are made again, each time with more triangles in the version that fails, up to MORE times as many. deep: models that had holes; for these, what shows only far inside stays too.
    lamps: models whose lights came out wrong; each light becomes a little pane by itself. tint: how much lighter or darker its color has to become, by model and version; of people only their hair."""
    bad = {}
    with tempfile.TemporaryDirectory(prefix="lod_", delete="--keep" not in sys.argv) as tmp:
        at = {f: os.path.join(tmp, str(i)) for i, f in enumerate(files)}
        if not compare_only:
            lots = max(1, math.ceil(len(files) / 12))
            with ThreadPoolExecutor(n) as ex:
                done = 0
                for i, b in enumerate(ex.map(lambda i: make(files[i::lots], at, to, tmp, more, deep, extra, lamps, tint), range(lots))):
                    bad.update(b)
                    done += len(files[i::lots])
                    print(f"MADE {done} of {len(files)} models", flush=True)
        ready, jobs = [f for f in files if f not in bad], []
        for f in ready:
            size, middle, across, light = extent(f)
            lv = [k for k in levels(kind_of(f)) if os.path.exists(beside(f, k, to))]
            os.makedirs(at[f], exist_ok=True)
            clips = bool(load(f)[0].get("animations"))
            for name, p in [("full", f)] + [(f"light{k}", beside(f, k, to)) for k in lv]:
                still(p, os.path.join(at[f], name + ".glb"), False)
            if clips and load(f)[0].get("skins") and 3 in lv:          # the farthest version shows people as they stand idle
                still(f, os.path.join(at[f], "full_idle.glb"), "Idle")
            if clips:
                # the lighter version goes through the full model's clips, as it would in the game
                still(f, os.path.join(at[f], "full_moved.glb"), True)
                pose(f, beside(f, 1, to), os.path.join(at[f], "light1_moved.glb"))
            jobs.append(dict(folder=at[f], levels=lv, size=size, middle=middle, across=across, light=light, views=list(VIEWS.values()), mend=True, pixels={k: SCREEN[k] * HEIGHT for k in lv}, moved=clips,
                             hair=[m["name"] for m in load(f)[0].get("materials", []) if m.get("alphaMode") == "MASK" and load(f)[0].get("skins")]))
        if jobs:
            blender("lod_compare.py", jobs, tmp)
        for f in ready:
            by = os.path.join(at[f], "by.json")
            for k, x in json.load(open(by)).items() if os.path.exists(by) else ():
                brighten(beside(f, int(k), to), x)
        again, inside, extra, dim, tint = [], set(deep), dict(extra), set(lamps), dict(tint)
        for f, job in zip(ready, jobs):
            lv, result, notes, wrong = job["levels"], {}, {}, []
            open_ = {k: read_note(beside(f, k, to), "holes") for k in lv if k in MOST}
            if None in open_.values():
                open_ = look_for_holes(f, to)
            costs = {0: weight(f), **{k: weight(beside(f, k, to)) for k in lv}}
            counts = {k: x["triangles"] for k, x in costs.items()}
            for k in lv:
                try:
                    r = judge(at[f], k, job["light"] > 0)
                except FileNotFoundError as e:
                    wrong.append(f"LOD{k} could not be drawn: {e}")
                    continue
                over = [f"{n} {r[n]:+.2f}" if n not in ("outline", "color", "hair_color") else f"{n} {r[n]:.2f}" for n, most in LIMIT[k].items() if n in r and abs(r[n]) > most]
                if k in open_:
                    r["holes"] = open_[k]
                    over += [f"holes of {open_[k]:.0f} square pixels"] if open_[k] > MOST[k] else []
                wrong += [f"LOD{k} {x}" for x in over]
                result[k] = dict(r, **costs[k], bytes=os.path.getsize(beside(f, k, to)))
                notes[k] = (f"LOD{k} at {SCREEN[k]:.0%} of the screen: outline {r['outline']:.2f} px off, drawn area {r['area']:+.1%}, color {r['color']:.1f} of 255 off, brightness {r['bright']:+.1%}"
                            + (f", lights {r['glow']:+.0%}" if "glow" in r else "") + (f", hair {r['hair']:+.0%} and its color {r['hair_color']:.1f} off" if "hair" in r else "") + ("   FAILS: " + ", ".join(over) if over else ""))
            if notes:
                folder = os.path.join(to, "pictures") if to else os.path.join(OUT, "pictures")
                os.makedirs(folder, exist_ok=True)
                sheet(at[f], rel(f), list(notes), notes, os.path.join(folder, rel(f)[:-4].replace("../", "").replace("/", "__") + ".jpg"), counts)
            unlit = f not in lamps and costs[0]["triangles"] < 200_000 and any(re.match(r"LOD[23] glow ", x) for x in wrong)
            dull = {k: r["hair_tint"] for k, r in result.items() if any(x.startswith(f"LOD{k} hair_color") for x in wrong)}
            dull |= {k: [1 / (1 + r["bright"])] * 3 for k, r in result.items() if k < 3 and not load(f)[0].get("skins") and any(x.startswith(f"LOD{k} bright") for x in wrong)}
            if wrong and more < MORE and not compare_only and (unlit or dull or any(x.startswith(("LOD1", "LOD2")) and not re.match(r"LOD\d (bright|glow|hair_color) ", x) for x in wrong)):        # more triangles don't mend a light or a color
                again.append(f)
                inside |= {f} if any("holes" in x for x in wrong) else set()
                dim |= {f} if unlit else set()
                if dull:
                    before = tint.get(f, {})
                    tint[f] = {**before, **{k: [min(max(a * b, .5), 2) for a, b in zip(before.get(k, (1, 1, 1)), by)] for k, by in dull.items()}}
                extra[f] = [x * 1.6 if any(re.match(fr"LOD{k} (?!bright|glow|hair_color)", w) for w in wrong) else x for k, x in enumerate(extra.get(f, (more, more)), 1)]
                print("AGAIN", rel(f), "; ".join(wrong), flush=True)
                continue
            if wrong:
                bad[f] = wrong
            add_to_report(to, {rel(f): dict(costs[0], bytes=os.path.getsize(f), passes=not wrong, fails=wrong, versions=result)})
            print(("FAIL " if wrong else "OK   ") + f"{1 + ready.index(f)} of {len(ready)}", rel(f), "triangles", " > ".join(f"{counts[k]:,}" for k in [0, *lv]),
                  "| draw calls", " > ".join(str(costs[k]["draws"]) for k in [0, *lv]), "| textures MB", " > ".join(f"{costs[k]['textures'] / 1e6:.2f}" for k in [0, *lv]), "| file MB", " > ".join(f"{os.path.getsize(p) / 1e6:.2f}" for p in [f] + [beside(f, k, to) for k in lv]),
                  "| outline", " ".join(f"{result[k]['outline']:.2f}" for k in result), "| color", " ".join(f"{result[k]['color']:.1f}" for k in result), "| " + "; ".join(wrong) if wrong else "", flush=True)
    return {**bad, **work(again, to, compare_only, n, more * 1.6, inside, extra, dim, tint)} if again else bad


EYES = {"three quarters": (30, 20), "side": (90, 5), "behind and above": (150, 30)}
FAR = (2000, 20000)                                                    # meters: universe-guide.md, section 13, "Three distances"


def view(files, to):
    """Ships and stations as a player sees them in space. {model: what is wrong}. The lighter version may not shimmer more than the full model does."""
    from PIL import Image, ImageDraw
    font, big = (letters(s) for s in (19, 26))
    bad, frames, jobs = {}, 6, []
    folder = os.path.join(to or OUT, "views")
    os.makedirs(folder, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lod_", delete="--keep" not in sys.argv) as tmp:
        for i, f in enumerate(files):
            size, middle, across, light = extent(f)
            at, seen = os.path.join(tmp, str(i)), []
            os.makedirs(at)
            still(f, os.path.join(at, "full.glb"), False)
            for far in FAR:
                share = size / far * 960 / math.tan(math.radians(42.5)) / 1080
                k = max([k for k in levels(kind_of(f)) if share < SCREEN[k]], default=0)
                seen.append((far, f"light{k}" if k else "full"))
                if k:
                    still(beside(f, k, to), os.path.join(at, f"light{k}.glb"), False)
            jobs.append(dict(folder=at, middle=middle, across=across, light=light, distances=seen, views=list(EYES.values()), frames=frames))
        blender("lod_view.py", jobs, tmp, "--here")                   # its models lie in folders that only this computer has
        for f, job in zip(files, jobs):
            read = lambda n: np.asarray(Image.open(os.path.join(job["folder"], n + ".png")).convert("RGBA"), float) / 255
            lin = lambda x: (np.where(x[..., :3] <= .04045, x[..., :3] / 12.92, ((x[..., :3] + .055) / 1.055) ** 2.4) @ (.2126, .7152, .0722)) * x[..., 3]
            cell, wrong = 300, []
            im = Image.new("RGB", (6 * (cell + 8) + 8, 50 + len(FAR) * (2 * cell + 100)), (38, 40, 45))
            d = ImageDraw.Draw(im)
            d.text((12, 10), rel(f) + ": as a player sees it, 1920 x 1080, 85 degrees wide", (255, 255, 255), big)
            for row, (far, name) in enumerate(job["distances"]):
                both = [[read(f"{far}_{v}_{who}") for who in ("full", "light")] for v in range(len(EYES))]
                m = [measure(a, b) for a, b in both]
                say = dict(outline=np.mean([x["outline"] for x in m]), color=np.mean([x["color"] for x in m]), bright=sum(x["light"] for x in m) / max(sum(x["full"] for x in m), 1e-9) - 1)
                if job["light"] > 0:
                    a, b = (sum(lin(read(f"{far}_{v}_{who}_glow")).sum() for v in range(len(EYES))) for who in ("full", "light"))
                    say["glow"] = b / a - 1 if a > .5 else 0                 # less than half a pixel of light says nothing
                flick = []                                             # the light that is in the wrong place in a game's picture, as a share of all
                for who in ("full", "light"):
                    pairs = [[lin(read(f"{far}_{v}_{who}_{q}{k}")) for q in ("game", "true")] for v in range(len(EYES)) for k in range(frames)]
                    flick.append(sum(np.abs(g - t).sum() for g, t in pairs) / max(sum(t.sum() for _, t in pairs), 1e-9))
                say["shimmer"] = flick[1]
                most = LIMIT[int(name[-1])] if name != "full" else {}
                over = [k for k, x in say.items() if k in most and abs(x) > most[k]] + (["shimmer"] if flick[1] > flick[0] * 1.15 + .01 else [])
                wrong += [f"{far / 1000:g} km: {k} {say[k]:+.2f}" for k in over]
                y = 50 + row * (2 * cell + 100)
                d.text((12, y), f"{far / 1000:g} km, {name.replace('light', 'LOD')}: outline {say['outline']:.2f} px off, color {say['color']:.1f} of 255, brightness {say['bright']:+.0%}"
                       + (f", lights {say['glow']:+.0%}" if "glow" in say else "") + f"; shimmers {flick[1]:.1%}, the full model {flick[0]:.1%}" + ("   FAILS: " + ", ".join(over) if over else ""), (255, 150, 120) if over else (200, 225, 200), font)
                for c in range(6):
                    v, who = c // 2, ("full", "light")[c % 2]
                    for line, n in enumerate((f"{far}_{v}_{who}", f"{far}_{v}_{who}_game{frames - 1}")):
                        a = Image.open(os.path.join(job["folder"], n + ".png")).convert("RGBA")
                        a = Image.alpha_composite(Image.new("RGBA", a.size, (0, 0, 0, 255)), a).convert("RGB")
                        s = max(1, cell // max(a.size))
                        a = a.resize((a.size[0] * s, a.size[1] * s), Image.NEAREST)
                        a = a.crop((a.size[0] // 2 - cell // 2, a.size[1] // 2 - cell // 2, a.size[0] // 2 + cell // 2, a.size[1] // 2 + cell // 2))
                        im.paste(a, (8 + c * (cell + 8), y + 50 + line * (cell + 4)))
                    d.text((10 + c * (cell + 8), y + 27), ("full model" if who == "full" else name.replace("light", "LOD")) + (f", enlarged {s} times" if s > 1 else ", real size"), (235, 235, 235), font)
                print("SEEN", rel(f), f"{far / 1000:g} km", name, " ".join(f"{k} {x:.3f}" for k, x in say.items()), f"full model's shimmer {flick[0]:.3f}", "FAILS " + ", ".join(over) if over else "ok", flush=True)
            im.save(os.path.join(folder, rel(f)[:-4].replace("/", "__") + ".jpg"), quality=92)
            if wrong:
                bad[f] = wrong
    return bad


def pose(full, light, to):
    """The lighter version with every node where the full model's clips put it."""
    still(light, to, False)
    there = tempfile.mktemp(suffix=".glb")
    still(full, there, True)
    a, _ = load(there)
    os.remove(there)
    j, blob = load(to)
    where = {n.get("name"): n for n in a["nodes"]}
    for n in j["nodes"]:
        if n.get("name") in where:
            for k in ("translation", "rotation", "scale"):
                n.pop(k, None)
                if k in where[n["name"]]:
                    n[k] = where[n["name"]][k]
    from zfight import save
    save(to, j, blob)


def main():
    a = sys.argv[1:]
    take = lambda name, default=None: (a.pop(a.index(name) + 1), a.remove(name))[0] if name in a else default
    to, lots, more = take("--to"), int(take("--at-once", 2)), float(take("--more", 1))
    files = find([x for x in a if not x.startswith("-")])
    if "--missing" in a:
        return 1 if any(what == HOLED for _, what in warn(files).values()) else 0
    if not [x for x in a if not x.startswith("-")]:
        sys.exit(__doc__)
    for f in files:
        if kind_of(f) in OTHER:
            print(f"SKIPPED {rel(f)}: a {kind_of(f)} needs {OTHER[kind_of(f)]}, which this tool doesn't make")
    files = [f for f in files if kind_of(f) in NEED]
    if "--new" in a:
        files = list(missing(files, to))
    if to:
        os.makedirs(to, exist_ok=True)
    files.sort(key=os.path.getsize, reverse=True)
    import farm
    away = not farm.there() and "--here" not in a and ({"--farm", "--there"} & set(a) or len(files) > 2) and not any(rel(f).startswith("..") for f in files)      # one laptop is no match for twenty computers
    if "--holes" in a and not away:
        bad = {f: found for f in files for found in [look_for_holes(f, to)] if any(n > MOST[k] for k, n in found.items())}
        print(f"LOOKED FOR HOLES in the versions of {len(files)} models, {len(bad)} have some")
        for f, found in bad.items():
            print("FAIL", rel(f), ", ".join(f"LOD{k} {n:.0f} square pixels" for k, n in found.items()))
        return 1 if bad and not farm.there() else 0
    if "--view" in a:
        bad = view([f for f in files if kind_of(f) not in CROWDS], to)
        print(f"SEEN FROM SPACE: {len(files)} models, {len(bad)} fail. Pictures: {os.path.join(to or OUT, 'views')}")
        for f, w in bad.items():
            print("FAIL", rel(f), "; ".join(w))
        return 1 if bad else 0
    bad = {} if not files else work_there(files, to, more, *[x for x in ("--compare", "--holes") if x in a]) if away else work(files, to, "--compare" in a, lots, more)
    if farm.there():                                                   # on a runner: the job went well even when a version fails, and the report says so
        return 0
    print(f"LIGHTER VERSIONS of {len(files)} models {'looked into' if '--holes' in a else 'compared' if '--compare' in a else 'made'}, {len(bad)} fail. Pictures: {os.path.join(to or OUT, 'pictures')}")
    for f, w in bad.items():
        print("FAIL", rel(f), "; ".join(w))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
