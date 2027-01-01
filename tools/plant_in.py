"""Puts finished models into a room: a node whose extras say {"plant": "elm_b"} (Plant_<kind>_<nn>, as a rule) gets that shape from plants/<kind>/<kind>.glb below it, and
a node whose extras say {"model": "trade/containers/stelk_crate_l.glb"} gets that whole file, without its clips. {"pictures": {"Field_Owner": "trade/tags/pictures/owner/stelk.png"}}
beside "model" gives a material of it another picture, and {"lod": 1} beside "plant" takes the lighter version, for what nobody comes near.

    python tools/plant_in.py <room.glb> [more.glb]          plants it in place; run it again whenever the plants or models have changed
    python tools/plant_in.py <room.glb> --out               takes the plants out again (stand-ins don't come back: build the room for that)

It copies the file's own data and decodes nothing, so a plant arrives exactly as it was made: wind colors, tangents, light through leaves, extras, collision. A shape
that stands in a room several times is stored once, and so is each picture. A stand-in, which is a mesh that the Plant_ node itself carries, makes way for it; a node
without "plant" keeps its own. The shape's place in its own file, where it only stands beside the others, is dropped.
Do it last, after finish.py.
"""
import copy
import hashlib
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KINDS = {"pot": "pots", "vase": "pots", "glass": "pots"}                # shapes whose first word isn't the name of their folder
PICTURES = {}
TEXTURES = ("baseColorTexture", "metallicRoughnessTexture", "normalTexture", "occlusionTexture", "emissiveTexture", "specularTexture", "specularColorTexture", "diffuseTransmissionTexture", "diffuseTransmissionColorTexture",
            "transmissionTexture", "thicknessTexture", "clearcoatTexture", "clearcoatRoughnessTexture", "clearcoatNormalTexture", "sheenColorTexture", "sheenRoughnessTexture")


def read(path):
    with open(path, "rb") as f:
        b = f.read()
    n = struct.unpack("<I", b[12:16])[0]
    at = 20 + n
    return json.loads(b[20:at]), (b[at + 8:at + 8 + struct.unpack("<I", b[at:at + 4])[0]] if at < len(b) else b"")


def write(path, j, data):
    data += b"\0" * (-len(data) % 4)
    j["buffers"] = [{"byteLength": len(data)}]
    s = json.dumps(j, separators=(",", ":"), ensure_ascii=False).encode()
    s += b" " * (-len(s) % 4)
    with open(path + ".new", "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(s) + len(data)) + struct.pack("<I4s", len(s), b"JSON") + s + struct.pack("<I4s", len(data), b"BIN\0") + data)
    os.replace(path + ".new", path)


def slots(material):
    """Every place in a material that names a texture."""
    todo = [material]
    while todo:
        d = todo.pop()
        for k, v in (d.items() if isinstance(d, dict) else enumerate(d)):
            if k in TEXTURES:
                yield v
            elif isinstance(v, (dict, list)) and k != "extras":
                todo.append(v)


def accessors(j, mesh):
    for p in mesh["primitives"]:
        yield from ((p["attributes"], k) for k in p["attributes"])
        if "indices" in p:
            yield p, "indices"
        for t in p.get("targets", ()):
            yield from ((t, k) for k in t)


class Copy:
    """Carries things from one file into another, each thing once."""

    def __init__(self, src, data, dst, out):
        self.src, self.data, self.dst, self.out, self.done = src, data, dst, out, {}

    def take(self, what, i, change=lambda d: None):
        if (what, i) not in self.done:
            d = copy.deepcopy(self.src[what][i])
            change(d)
            self.dst.setdefault(what, []).append(d)
            self.done[what, i] = len(self.dst[what]) - 1
        return self.done[what, i]

    def view(self, i):
        def f(d):
            a = d.get("byteOffset", 0)
            self.out.extend(b"\0" * (-len(self.out) % 4))
            d["byteOffset"], d["buffer"] = len(self.out), 0
            self.out.extend(self.data[a:a + d["byteLength"]])
        return self.take("bufferViews", i, f)

    def accessor(self, i):
        def f(d):
            if "bufferView" in d:
                d["bufferView"] = self.view(d["bufferView"])
            for k in ("indices", "values"):
                if "sparse" in d:
                    d["sparse"][k]["bufferView"] = self.view(d["sparse"][k]["bufferView"])
        return self.take("accessors", i, f)

    def image(self, i):
        if ("images", i) not in self.done and "bufferView" in self.src["images"][i]:     # the same picture from another file, such as a plant and its lighter version, is there already
            v = self.src["bufferViews"][self.src["images"][i]["bufferView"]]
            a = v.get("byteOffset", 0)
            k = id(self.dst), hashlib.md5(self.data[a:a + v["byteLength"]]).digest()
            if k in PICTURES:
                self.done["images", i] = PICTURES[k]
            else:
                PICTURES[k] = self.take("images", i, lambda d: d.update(bufferView=self.view(d["bufferView"])))
        return self.take("images", i)

    def texture(self, i):
        def f(d):
            if "source" in d:
                d["source"] = self.image(d["source"])
            if "sampler" in d:
                d["sampler"] = self.take("samplers", d["sampler"])
            for e in d.get("extensions", {}).values():
                if "source" in e:
                    e["source"] = self.image(e["source"])
        return self.take("textures", i, f)

    def material(self, i):
        def f(d):
            for s in slots(d):
                s["index"] = self.texture(s["index"])
        return self.take("materials", i, f)

    def mesh(self, i):
        def f(d):
            for o, k in accessors(self.src, d):
                o[k] = self.accessor(o[k])
            for p in d["primitives"]:
                if "material" in p:
                    p["material"] = self.material(p["material"])
        return self.take("meshes", i, f)


def without(j, data, gone):
    """The file again without these nodes and without anything that only they used."""
    new, out = {k: v for k, v in j.items() if k not in ("nodes", "meshes", "materials", "textures", "images", "samplers", "accessors", "bufferViews", "skins", "animations")}, bytearray()
    c = Copy(j, data, new, out)
    keep = [i for i in range(len(j["nodes"])) if i not in gone]
    at = {i: k for k, i in enumerate(keep)}
    for what, fn in (("meshes", c.mesh), ("materials", c.material)):         # in their old order, as far as anything still uses them
        used = {j["nodes"][i]["mesh"] for i in keep if "mesh" in j["nodes"][i]}
        if what == "materials":
            used = {p["material"] for m in used for p in j["meshes"][m]["primitives"] if "material" in p}
        for i in sorted(used):
            fn(i)
    new["nodes"] = []
    for i in keep:
        n = copy.deepcopy(j["nodes"][i])
        if "mesh" in n:
            n["mesh"] = c.mesh(n["mesh"])
        if "children" in n:
            n["children"] = [at[k] for k in n["children"] if k in at]
            if not n["children"]:
                del n["children"]
        new["nodes"].append(n)
    for s in new.get("scenes", ()):
        s["nodes"] = [at[k] for k in s.get("nodes", ()) if k in at]
    for s in j.get("skins", ()):
        s = copy.deepcopy(s)
        s["joints"] = [at[k] for k in s["joints"]]
        if "skeleton" in s:
            s["skeleton"] = at[s["skeleton"]]
        if "inverseBindMatrices" in s:
            s["inverseBindMatrices"] = c.accessor(s["inverseBindMatrices"])
        new.setdefault("skins", []).append(s)
    for a in j.get("animations", ()):
        a = copy.deepcopy(a)
        for s in a["samplers"]:
            s["input"], s["output"] = c.accessor(s["input"]), c.accessor(s["output"])
        a["channels"] = [x for x in a["channels"] if x["target"].get("node") in at]
        for x in a["channels"]:
            x["target"]["node"] = at[x["target"]["node"]]
        new.setdefault("animations", []).append(a)
    return new, out


def repaint(c, pictures, drawn):
    """Gives materials of the file that c copies from another picture for their color. drawn: the pictures that the room holds already."""
    for name, png in pictures.items():
        m = next(m for m in c.src["materials"] if m["name"] == name)
        if png not in drawn:
            with open(os.path.join(HERE, "..", png), "rb") as f:
                b = f.read()
            c.out.extend(b"\0" * (-len(c.out) % 4))
            c.dst.setdefault("bufferViews", []).append({"buffer": 0, "byteOffset": len(c.out), "byteLength": len(b)})
            c.out.extend(b)
            c.dst.setdefault("images", []).append({"name": os.path.basename(png)[:-4], "mimeType": "image/png" if b[:4] == b"\x89PNG" else "image/jpeg", "bufferView": len(c.dst["bufferViews"]) - 1})
            drawn[png] = len(c.dst["images"]) - 1
        for s in [s for s in slots(m) if s is m.get("pbrMetallicRoughness", {}).get("baseColorTexture") or s is m.get("emissiveTexture")]:
            c.src["textures"].append({"name": name, "source": -1})
            s["index"] = len(c.src["textures"]) - 1
            c.dst.setdefault("textures", []).append({"source": drawn[png]})
            c.done["textures", s["index"]] = len(c.dst["textures"]) - 1


def below(j, i):
    yield i
    for k in j["nodes"][i].get("children", ()):
        yield from below(j, k)


def plant(path, empty=False):
    j, data = read(path)
    old = [i for i, n in enumerate(j["nodes"]) if n.get("extras", {}).get("planted")]
    wants = lambda n: not empty and (n.get("extras", {}).get("plant") or n.get("extras", {}).get("model"))     # noqa: E731
    stand_ins = [n for n in j["nodes"] if wants(n) and "mesh" in n]
    for n in stand_ins:
        del n["mesh"]
    data = bytearray(data)
    if old or stand_ins:
        j, data = without(j, bytes(data), {k for i in old for k in below(j, i)})
    todo = [n for n in j["nodes"] if wants(n)]
    files, drawn, tris = {}, {}, 0
    for n in todo:
        file, pictures = n["extras"].get("model"), n["extras"].get("pictures", {})
        shape = n["extras"].get("plant")
        kind = file + json.dumps(pictures, sort_keys=True) if file else KINDS.get(shape.split("_")[0], shape.split("_")[0]) + (f"_LOD{n['extras']['lod']}" if n["extras"].get("lod") else "")
        if kind not in files:
            src = read(os.path.join(HERE, "..", file or f"plants/{kind.split('_')[0]}/{kind}.glb"))
            files[kind] = Copy(*src, j, data), {m["name"]: i for i, m in enumerate(src[0]["nodes"])}
            repaint(*files[kind][:1], pictures, drawn)
            for k in ("extensionsUsed", "extensionsRequired"):
                j[k] = sorted({*j.get(k, ()), *src[0].get(k, ())})
                if not j[k]:
                    del j[k]
        c, names = files[kind]
        if file:
            shape = c.src["nodes"][c.src["scenes"][c.src.get("scene", 0)]["nodes"][0]]["name"]
        if shape not in names:
            raise SystemExit(f"{path}: {n['name']} wants {shape}, and plants/{kind}/{kind}.glb has no such shape: {sorted(x for x in names if x.startswith(kind + '_') and not x.endswith(('_Leaves', '_Wood')))}")

        def node(i, top=False):
            nonlocal tris
            d = copy.deepcopy(c.src["nodes"][i])
            kids = d.pop("children", [])
            if top:
                d.pop("translation", None)
                d.setdefault("extras", {})["planted"] = True
            d["name"] = n["name"] + "_Shape" if top else n["name"] + "_" + d["name"] if file else n["name"] + d["name"][len(shape):] if d["name"].startswith(shape) else d["name"].replace(shape, n["name"])
            for word in ("Collision", "Trigger"):
                if d["name"].startswith(f"{n['name']}_{word}"):
                    d["name"] = word + "_" + n["name"] + d["name"][len(n["name"]) + 1 + len(word):]
            if "mesh" in d:
                d["mesh"] = c.mesh(d["mesh"])
                if not d["name"].startswith(("Collision", "Trigger")):
                    tris += sum(j["accessors"][p["indices"]]["count"] // 3 for p in j["meshes"][d["mesh"]]["primitives"] if "indices" in p)
            j["nodes"].append(d)
            me = len(j["nodes"]) - 1
            kids = [node(k) for k in kids]
            if kids:
                d["children"] = kids
            return me
        n["children"] = n.get("children", []) + [node(names[shape], True)]
    write(path, j, bytes(data))
    print(f"PLANTED {path}: {len(todo)} things of {len(files)} kinds, {tris} triangles in the scene, {len(j.get('images', ()))} pictures, {os.path.getsize(path) / 1e6:.1f} MB")


if __name__ == "__main__":
    for p in sys.argv[1:]:
        if not p.startswith("--"):
            plant(p, "--out" in sys.argv)
