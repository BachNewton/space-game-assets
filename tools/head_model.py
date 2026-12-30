"""Turns a designed head into one Blender mesh with morph targets, one palette material and a talking clip.

    from head_model import build
    obj = build("human")                      # or build(name, spec) with your own spec shaped like face_species.SPECIES[...]

Origin: middle of the head, facing -Y, meters. Place it so the neck runs down into the collar, then weight it to the
skeleton: vertex group "head" has everything above the neck, "neck" the rest, blended. All colors sit in one small palette
picture, so a game can recolor a person by swapping that picture. Morph targets: viseme_* (the 15 standard mouth shapes),
blink, smile, frown, brows_*, eyes_wide, squint, look_*. Clips: Mouth_Talk (a sample line) and Blink.
"""
import bpy
import numpy as np
from face import Head, VISEMES, FACES, ease
from face_species import SPECIES

LINE = "sil DD E RR I SS sil aa PP E nn sil O U TH I SS DD aa RR sil kk aa nn U sil CH E FF aa sil".split()


def colors(s):
    k, h = np.array(s["skin"]), s["hair"]
    dark = s.get("band") or tuple(k * .62)
    return dict(skin=(k, .6, 0), ears=(k, .6, 0), lips=(k * .8, .5, 0), lids=(k * .93, .6, 0), mouth=((.06, .012, .014), .7, 0), teeth=((.8, .78, .72), .35, 0), tongue=((.36, .07, .07), .5, 0),
                eye=((.82, .82, .8), .25, 0), iris=((.012, .009, .009), .12, 0), brow=(h, .7, 0), hair=(h, .7, 0), sign_hair=(h, .6, 0), sign_gold=((.75, .45, .13), .3, 1), sign_dark=((.05, .04, .05), .6, 0),
                sign_mark=((.86, .78, .66), .5, 0), sign_freckle=((.8, .62, .46), .6, 0), sign_horn=((.42, .34, .27), .45, 0), sign_skin1=(k * .96, .6, 0), sign_skin2=(k * .7, .5, 0), sign_dark2=(dark, .6, 0), sign_seam=(k * .55, .5, 0)) | s.get("colors", {})


def palette(name, col, clay):
    keys, imgs = list(col), []
    for kind in ("color", "rough"):
        px = np.ones((32, 32, 4), np.float32)
        for i, k in enumerate(keys):
            c, r, m = col[k]
            x = np.array((0, r, m)) if kind == "rough" else np.array((.4, .4, .4) if clay and k not in ("iris", "mouth") else c, float)
            if kind == "color":
                x = np.where(x < .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055)
            px[i // 8 * 4:i // 8 * 4 + 4, i % 8 * 4:i % 8 * 4 + 4, :3] = x
        im = bpy.data.images.new(f"{name}_face_{kind}", 32, 32)
        im.colorspace_settings.name = "sRGB" if kind == "color" else "Non-Color"
        im.pixels.foreach_set(px.ravel())
        im.pack()
        imgs.append(im)
    m = bpy.data.materials.new(name + "_Face")
    m.use_nodes = True
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    t = [nt.nodes.new("ShaderNodeTexImage") for _ in imgs]
    for a, im in zip(t, imgs):
        a.image, a.interpolation = im, "Closest"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t[0].outputs[0], b.inputs["Base Color"])
    nt.links.new(t[1].outputs[0], sep.inputs[0])
    nt.links.new(sep.outputs["Green"], b.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], b.inputs["Metallic"])
    return m, {k: ((i % 8 * 4 + 2) / 32, (i // 8 * 4 + 2) / 32) for i, k in enumerate(keys)}


def build(name, spec=None, clay=False, floor=None, clips=True, only=None, mat=None, loose=False):
    """only: a test on part names, to make just the hair, or everything but the hair. mat: a (material, cells) pair to share. loose: only hair and signs, much quicker. floor: height below the head's middle where the collar hides the neck; anything lower is flattened there."""
    s = spec or SPECIES[name]
    h = Head(**s["head"])
    shape = h.loose_parts if loose else h.parts
    rest = shape()
    order = [k for k in rest if k != "lips" and (only is None or only(k))]
    faces, part, at = [], [], 0
    for k in order:
        for q in ([k, "lips"] if k == "skin" else [k]):                      # lips share the skin's points
            faces += [tuple(i + at for i in f) for f in rest[q][1]]
            part += [q] * len(rest[q][1])
        at += len(rest[k][0])
    low = -(h.s["h"] + .06) if floor is None else floor

    def points(p):
        v = np.concatenate([p[k][0] for k in order]).copy()
        body = np.concatenate([np.full(len(p[k][0]), k in ("skin", "hair") and not (k == "hair" and (h.hair or {}).get("long"))) for k in order])
        v[body, 2] = np.maximum(v[body, 2], low)
        return v
    base = points(rest)
    used = np.unique([i for f in faces for i in f])
    ix = np.full(len(base), -1)
    ix[used] = np.arange(len(used))
    me = bpy.data.meshes.new(name + "_Head")
    me.from_pydata(base[used].tolist(), [], [tuple(int(ix[i]) for i in f) for f in faces])
    o = bpy.data.objects.new(name + "_Head", me)
    bpy.context.collection.objects.link(o)
    mat, cell = mat or palette(name, colors(s), clay)
    me.materials.append(mat)
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", np.array([cell[part[p.index]] for p in me.polygons for _ in p.loop_indices], np.float32).ravel())
    me.shade_smooth()
    o["half_height"] = h.s["h"]
    g = [o.vertex_groups.new(name=n) for n in ("head", "neck")]
    z = base[used][:, 2]
    w = ease(z, -h.s["h"] * 1.12, -h.s["h"] * .8)
    solid = np.concatenate([np.full(len(rest[k][0]), k not in ("skin", "hair")) for k in order])[used]
    w[solid & (z > -h.s["h"] * 1.3)] = 1
    for i, x in enumerate(w):
        if x > .001:
            g[0].add([i], float(x), "REPLACE")
        if x < .999:
            g[1].add([i], float(1 - x), "REPLACE")
    o.shape_key_add(name="Basis")
    for k, pose in [("viseme_" + a, b) for a, b in VISEMES.items()] + list(FACES.items()):
        key = o.shape_key_add(name=k, from_mix=False)
        key.data.foreach_set("co", points(shape(**pose))[used].astype(np.float32).ravel())
        key.value = 0
    if clips:
        clip(o, "Mouth_Talk", talk())
        clip(o, "Blink", {"blink": [(1, 0), (60, 0), (62, 1), (63, 1), (66, 0), (96, 0)]})
    return o


def talk(line=LINE, step=3, start=1):
    keys = {}
    for i, v in enumerate(line):
        f = start + i * step
        for a, b in ((f - step, 0), (f, .9), (f + step, 0)):
            keys.setdefault("viseme_" + v, {})
            keys["viseme_" + v][a] = max(b, keys["viseme_" + v].get(a, 0))
    end = start + len(line) * step
    return {k: sorted((f, x) for f, x in v.items() if start <= f <= end) for k, v in keys.items() if k != "viseme_sil"}


def clip(o, name, keys):
    """One named clip on its own NLA track, driving morph targets."""
    k = o.data.shape_keys
    k.animation_data_create()
    act = bpy.data.actions.new(name)
    k.animation_data.action = act
    for n, pts in keys.items():
        for f, x in pts:
            k.key_blocks[n].value = x
            k.key_blocks[n].keyframe_insert("value", frame=f)
        k.key_blocks[n].value = 0
    slot = k.animation_data.action_slot
    k.animation_data.action = None
    t = k.animation_data.nla_tracks.new()
    t.name = name
    s = t.strips.new(name, 1, act)
    if slot:
        s.action_slot = slot
    return t


def old_head(body, head="head", neck="neck", share=.5):
    """Points of a character mesh that belong to its old head and neck: by skin weight."""
    ids = {g.index: g.name for g in body.vertex_groups}
    w = np.zeros((len(body.data.vertices), 2))
    for v in body.data.vertices:
        for g in v.groups:
            n = ids.get(g.group)
            if n in (head, neck):
                w[v.index, 0 if n == head else 1] += g.weight
    return w[:, 0] > share, w.sum(1) > share


def attach(o, rig, top, chin, y=None, head="head", neck="neck", hair_up=True):
    """Fits a built head (object from build) to a skeleton: top of the hair and chin at these heights in meters."""
    co = np.array([v.co for v in o.data.vertices])
    spec_h = o["half_height"]
    hi = co[:, 2].max() if hair_up else spec_h
    k = (top - chin) / (hi + spec_h)
    b = rig.data.bones[head]
    at = rig.matrix_world @ b.head_local
    o.scale = (k, k, k)
    o.location = (at.x, at.y if y is None else y, chin + spec_h * k)
    bpy.context.view_layer.update()
    m = o.matrix_world.copy()
    o.data.transform(m, shape_keys=True)
    o.matrix_world.identity()
    for g, n in zip(list(o.vertex_groups), (head, neck)):
        g.name = n
    o.parent = rig
    o.matrix_parent_inverse = rig.matrix_world.inverted()
    mod = o.modifiers.new("Armature", "ARMATURE")
    mod.object = rig
    return k
