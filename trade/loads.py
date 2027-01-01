"""Builds the filling of a crate for each good that travels in one: a tray with a place for each, and the good in every place.

    python make.py loads [load_tea ...]

Needs the finished goods. Origin below the middle: set it to a crate's Load_01 marker. The tray fills the crate to the top; only its upper layer holds real goods,
each a node Item_nn of its own, so that a game can take one out.
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# good: crate size, how it lies (degrees around X, Y, Z)
SIZE = {"s": (.560, .360, .218), "m": (.744, .544, .488), "l": (1.130, .730, .795), "cold": (.500, .444, .360), "fragile": (.560, .360, .218)}                  # room inside, a little less than the crates have
LOADS = {
    "air_scrubber": ("l", (0, 0, 0)), "antique": ("l", (0, 0, 0)), "bottled_fuel": ("l", (0, 0, 0)), "cipher_key": ("s", (0, 0, 0)), "contract_seal": ("s", (0, 0, 0)),
    "fever_medicine": ("s", (0, 0, 0)), "fireproof_cloth": ("m", (0, 0, 0)), "forged_papers": ("s", (0, 0, 0)), "glassware": ("m", (0, 0, 0)), "grain": ("m", (0, 0, 0)),
    "heat_pack": ("s", (0, 0, 0)), "listening_device": ("s", (0, 0, 0)), "manuscript": ("m", (0, 0, 0)), "medical_kit": ("m", (0, 0, 0)), "mended_cloth": ("m", (0, 0, 0)),
    "music": ("s", (90, 0, 90)), "oath_iron": ("s", (0, 0, 0)), "permit_stamp": ("s", (0, 0, 0)), "precision_lens": ("m", (0, 0, 0)), "ration": ("m", (0, 0, 0)),
    "reference_clock": ("l", (0, 0, 0)), "seed_stock": ("m", (0, 0, 0)), "ship_lamp": ("m", (0, 0, 0)), "ship_log": ("m", (0, 0, 0)), "side_arms": ("l", (0, 0, 0)),
    "spirits": ("m", (0, 0, 0)), "star_chart": ("m", (0, 0, 0)), "still_band": ("s", (0, 0, 0)), "stun_cells": ("m", (0, 0, 0)), "tea": ("m", (0, 0, 0)),
    "tinned_food": ("m", (0, 0, 0)), "toy": ("m", (0, 0, 0)), "translator": ("s", (0, 0, 0)),
}
LOADS.update({                                                         # laid down for the crates that keep cold or that hang on springs: <good>_<crate>
    "fever_medicine_cold": ("cold", (0, 0, 0)), "glassware_fragile": ("fragile", (90, 0, 0)), "manuscript_fragile": ("fragile", (0, 0, 0)),
    "precision_lens_fragile": ("fragile", (0, 0, 0)), "reference_clock_fragile": ("fragile", (90, 0, 0)),
})
MOST = 90000                                                           # triangles of all the goods in one load
ALL = ["load_" + g for g in LOADS]
if __name__ == "__main__" and "--list" in sys.argv:
    sys.exit(print(*ALL))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))


def read(path):
    d = open(path, "rb").read()
    n = struct.unpack("<I", d[12:16])[0]
    return json.loads(d[20:20 + n]), d[28 + n:]


def bounds(path):
    """Box around the good at rest, in Blender's axes."""
    import numpy as np
    from check_set import load, values
    from kit import Matrix, Quaternion, Vector
    j, blob = load(path)

    def at(n):
        if "matrix" in n:
            return np.reshape(n["matrix"], (4, 4)).T
        x, y, z, w = n.get("rotation", (0, 0, 0, 1))
        return Matrix.LocRotScale(Vector(n.get("translation", (0, 0, 0))), Quaternion((w, x, y, z)), Vector(n.get("scale", (1, 1, 1))))
    M, lo, hi = {}, np.full(3, 9e9), np.full(3, -9e9)
    todo = [(i, np.eye(4)) for i in j["scenes"][0]["nodes"]]
    while todo:
        i, m = todo.pop()
        M[i] = m @ np.array(at(j["nodes"][i]))
        todo += [(c, M[i]) for c in j["nodes"][i].get("children", [])]
    for i, n in enumerate(j["nodes"]):
        if "mesh" in n and not n.get("name", "").startswith("Collision"):
            for p in j["meshes"][n["mesh"]]["primitives"]:
                P = values(j, blob, p["attributes"]["POSITION"]).astype(float) @ M[i][:3, :3].T + M[i][:3, 3]
                P = np.stack([P[:, 0], -P[:, 2], P[:, 1]], 1)
                lo, hi = np.minimum(lo, P.min(0)), np.maximum(hi, P.max(0))
    return lo, hi


def of(load):
    """The good that a load holds."""
    return load.removesuffix("_cold").removesuffix("_fragile")


def plan(good):
    """Where each one stands: (x, y, z, turned), and the size of a place."""
    import numpy as np
    from kit import Matrix, R
    size, rot = LOADS[good]
    W, D, H = SIZE[size]
    lo, hi = bounds(os.path.join(HERE, "goods", of(good) + ".glb"))
    turn = R(rot[2], "Z") @ R(rot[1], "Y") @ R(rot[0], "X")
    c = np.array([(turn @ Matrix.Translation((x, y, z))).translation for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    lo, hi = c.min(0), c.max(0)
    s, gap = hi - lo, .018 if size in "ml" else .012
    best = None
    for q in (0, 1):                                                   # lengthwise or across, whichever holds more
        a, b = (s[1], s[0]) if q else (s[0], s[1])
        nx, ny = int((W - gap + .004) // (a + gap)), int((D - gap + .004) // (b + gap))
        if nx * ny and (best is None or nx * ny > best[0]):
            best = (nx * ny, nx, ny, q, a, b)
    if best is None or s[2] > H:
        raise ValueError(f"{good} {np.round(s, 3)} doesn't fit a crate of size {size}")
    _, nx, ny, q, a, b = best
    layers = max(1, int(H // (s[2] + .012)))
    base = H - s[2] - .004                                             # the upper layer ends just below the lid
    px, py = (W - gap) / nx, (D - gap) / ny
    at = [((i + .5) * px - (W - gap) / 2, (j + .5) * py - (D - gap) / 2) for j in range(ny) for i in range(nx)]
    return dict(size=size, room=(W, D, H), at=at, place=(a, b, s[2]), base=base, turn=(R(90, "Z") if q else Matrix()) @ turn, lo=lo, hi=hi, layers=layers, quarter=q)


def make(name):
    import kit
    import numpy as np
    from kit import Asset, Part, collide, mark, mat, rounded
    good = of(name[5:])
    p = plan(name[5:])
    W, D, H = p["room"]
    Asset(name, os.path.join(HERE, "loads", name + ".glb"), 2048 if p["size"] != "l" else 4096, .3, .2, 7 + ALL.index(name))
    a, b, h = p["place"]
    kit.S.look["plan"] = {k: np.array(v).tolist() for k, v in p.items()}
    b_ = Part("Tray")
    foam = mat("foam", (.045, .047, .052)) if p["size"] != "l" else mat("foam", (.085, .087, .090))
    deep = min(max(h * .55, .018), h * .8)
    hole = [[(x + u, y + v) for u, v in rounded(a + .005, b + .005, min(a, b) * .10, 4)] for x, y in p["at"]]
    b_.slab(rounded(W, D, .015, 4), hole, p["base"] + deep, foam, deep)
    collide((W, D, p["base"] + deep), (0, 0, (p["base"] + deep) / 2))
    mark("Load_Origin", (0, 0, 0))
    kit.S.look["good"] = lighter(good, len(p["at"])) or os.path.join(HERE, "goods", good + ".glb")
    kit.finish()


def lighter(good, count):
    """A copy of the good with fewer triangles, if a tray full of the real one is heavier than MOST. Its textures stay."""
    import bpy
    import kit
    keep = {o: o.name for o in bpy.data.objects}
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "goods", good + ".glb"))
    new = [o for o in bpy.data.objects if o not in keep]
    mine = [o for o in new if o.type == "MESH" and not o.name.startswith(("Collision", "Icosphere"))]
    total, path = sum(len(o.data.polygons) for o in mine) * count, None
    if total > MOST:
        for o in mine:
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.mesh.remove_doubles(threshold=1e-5)                # the file splits corners at every seam of the texture: closed again, they can't tear
            bpy.ops.object.mode_set(mode="OBJECT")
            if o.data.has_custom_normals:
                bpy.ops.mesh.customdata_custom_splitnormals_clear()
            o.data.set_sharp_from_angle(angle=.7)
            if len(o.data.polygons) > 60:
                m = o.modifiers.new("d", "DECIMATE")
                m.ratio = MOST / total
                bpy.ops.object.modifier_apply(modifier="d")
        bpy.ops.object.select_all(action="DESELECT")
        for o in new:
            if not o.name.startswith("Icosphere"):
                o.select_set(True)
        path = os.path.join(kit.RAW, good + "_light.glb")
        os.makedirs(kit.RAW, exist_ok=True)
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_animations=False)
    for o in new:
        bpy.data.objects.remove(o)
    return path


def fill(name, p, good):
    """Joins the painted tray and the good into one file: the mesh and the textures of the good are in it once, whatever their number.
    bake.py does this once the tray is painted. p: what plan() gave; good: the file of one of them."""
    import numpy as np
    path = os.path.join(HERE, "loads", name + ".glb")
    j, blob = read(path)
    g, gb = read(good)
    off = {k: len(j.get(k, [])) for k in ("accessors", "bufferViews", "images", "samplers", "textures", "materials", "meshes", "nodes")}
    blob = bytearray(blob) + b"\0" * (-len(blob) % 4)
    for v in g["bufferViews"]:
        v["byteOffset"] = v.get("byteOffset", 0) + len(blob)
        v["buffer"] = 0
    blob += gb
    for a in g["accessors"]:
        if "bufferView" in a:
            a["bufferView"] += off["bufferViews"]
    for i in g.get("images", []):
        i["bufferView"] += off["bufferViews"]
    for t in g.get("textures", []):
        t["source"] += off["images"]
        if "sampler" in t:
            t["sampler"] += off["samplers"]

    def textures(o):
        for k, v in o.items():
            if isinstance(v, dict):
                if "Texture" in k:
                    v["index"] += off["textures"]
                else:
                    textures(v)
    for m in g["materials"]:
        textures(m)
    for m in g["meshes"]:
        for q in m["primitives"]:
            q["attributes"] = {k: v + off["accessors"] for k, v in q["attributes"].items()}
            q["indices"] += off["accessors"]
            if "material" in q:
                q["material"] += off["materials"]
    for k in ("accessors", "bufferViews", "images", "samplers", "textures", "materials", "meshes"):
        j.setdefault(k, []).extend(g.get(k, []))
        if not j[k]:
            del j[k]
    for k in ("extensionsUsed", "extensionsRequired"):
        if g.get(k):
            j[k] = sorted(set(j.get(k, []) + g[k]))
    root = j["scenes"][j.get("scene", 0)]["nodes"][0]
    groot = g["scenes"][g.get("scene", 0)]["nodes"][0]
    flip = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]], float)     # Blender's axes to glTF's
    p = {k: np.array(v) for k, v in p.items()}
    c, rng = (p["lo"] + p["hi"]) / 2, np.random.default_rng(len(name) - 5)

    def copy(i, count):
        """A node and what hangs on it, without collision and markers."""
        n = {k: v for k, v in g["nodes"][i].items() if k != "children"}
        kids = [x for x in (copy(k, count) for k in g["nodes"][i].get("children", []) if not g["nodes"][k].get("name", "").startswith("Collision")) if x is not None]
        if "mesh" in n:
            n["mesh"] += off["meshes"]
        elif not kids:
            return None
        n["name"] = f"{n.get('name', 'Part')}_{count:02d}"
        if kids:
            n["children"] = kids
        j["nodes"].append(n)
        return len(j["nodes"]) - 1

    for k, (x, y) in enumerate(p["at"]):
        m = np.array(p["turn"])
        t = np.eye(4)
        mid = np.array([c[0], c[1], p["lo"][2]])                       # middle of its underside, after turning
        q = np.eye(4)
        if p["quarter"]:
            q[:3, :3] = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]
        t[:3, 3] = np.array([x, y, p["base"] + .0005]) - (q[:3, :3] @ mid)
        w = np.eye(4)
        a = np.radians(rng.uniform(-.5, .5))
        w[:2, :2] = [[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]
        w[:3, 3] = np.array([x, y, 0]) - w[:3, :3] @ np.array([x, y, 0])
        m = flip @ w @ t @ m @ np.linalg.inv(flip)
        i = copy(groot, k + 1)
        n = j["nodes"][i]
        for key in ("translation", "rotation", "scale"):
            n.pop(key, None)
        n["name"], n["matrix"] = f"Item_{k + 1:02d}", [round(float(v), 7) for v in m.T.ravel()]
        j["nodes"][root].setdefault("children", []).append(i)
    j["buffers"] = [dict(byteLength=len(blob))]
    text = json.dumps(j, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    blob += b"\0" * (-len(blob) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(blob)) + struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(blob), 0x004E4942) + blob)
    print(f"BUILT {name} holds {len(p['at'])} in {p['layers']} layers, crate size {p['size']}", flush=True)


if __name__ == "__main__":
    import kit
    kit.build([a for a in sys.argv if a in ALL] or ALL, make)
