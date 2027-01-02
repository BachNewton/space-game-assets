"""Builds a realistic person: MakeHuman's body and face, skin.py's pictures, a uniform with real folds, and bones in every finger.

    python tools/run_blender.py tools/person.py <person.json> <out folder> [head] [views]

A person file says who it is: body, face shapes, skin, hair, uniform. See common-resolve/crew/captain.json.
"""
import glob
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
MH = os.path.join(HERE, "makehuman")
ASSETS, TARGETS = os.path.join(MH, "assets"), os.path.join(MH, "blender", "extensions", "user_default", "mpfb", "data", "targets")
N = 4096
# the same places as in skin.py, which needs torch and so runs outside Blender
PLACES = {"head": ((.632, .172, .998, .866), True, (0, 0, 4096, 2160)), "hands": ((.355, .792, .772, .998), False, (0, 2184, 2456, 1213)),
          "arm_L": ((.626, .124, .754, .242), False, (1770, 3410, 744, 686)), "arm_R": ((.006, .124, .134, .242), False, (2530, 3410, 744, 686)),
          "neck": ((.10, .018, .67, .242), False, (0, 3410, 1746, 686)),
          "eyes": ((0, 0, 1, 1), False, (2480, 2184, 796, 796)), "teeth": ((0, 0, 1, 1), False, (3300, 2184, 796, 796))}
ARMS = {"hands": ((.355, .792, .772, .998), False, (0, 0, 4096, 2023)), "arm_L": ((.500, .095, .760, .290), False, (0, 2040, 2000, 1500)), "arm_R": ((0, .095, .260, .290), False, (2080, 2040, 2000, 1500))}    # as in skin.py
SWAY = 4                                         # bones in a tail of hair
SCALP, LAYERS = (.632, .172, .868, .866), 8


def move_uv(part, uv, places=PLACES):
    (l, t, r, b), turned, (x, y, w, h) = places[part]
    a, c = (uv[:, 0] - l) / (r - l), (1 - uv[:, 1] - t) / (b - t)
    if turned:
        a, c = c, a
    return np.stack([(x + a * w) / N, 1 - (y + c * h) / N], 1)


def hand_uv(uv):
    """A face of a hand, or of the forearm above it."""
    return move_uv("hands" if uv[:, 1].mean() < .4 else "arm_L" if uv[:, 0].mean() > .4 else "arm_R", uv)


def scalp_uv(layer, uv):
    l, t, r, b = SCALP
    a, c = (uv[:, 0] - l) / (r - l), (1 - uv[:, 1] - t) / (b - t)
    return np.stack([c, 1 - (layer + .01 + .98 * a) / LAYERS], 1)


def start():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for r in bpy.context.preferences.extensions.repos:
        if r.module == "user_default":
            r.use_custom_directory, r.custom_directory = True, os.path.join(MH, "blender", "extensions", "user_default")
    bpy.ops.preferences.addon_enable(module="bl_ext.user_default.mpfb")


class Part:
    """A piece of the person as plain arrays: points, faces (corner numbers), one UV per corner."""

    def __init__(self, ob, faces=None):
        me = ob.data
        self.src, self.ob = me, ob
        n = len(me.polygons)
        tot, idx = np.empty(n, int), np.empty(len(me.loops), int)
        me.polygons.foreach_get("loop_total", tot)
        me.loops.foreach_get("vertex_index", idx)
        uv = np.empty(len(me.loops) * 2)
        me.uv_layers[0].data.foreach_get("uv", uv)
        start_ = np.concatenate([[0], np.cumsum(tot)])
        keep = np.arange(n) if faces is None else np.flatnonzero(faces)
        self.loops = [np.arange(start_[k], start_[k + 1]) for k in keep]
        used = np.unique(np.concatenate([idx[l] for l in self.loops]))
        new = np.full(len(me.vertices), -1)
        new[used] = np.arange(len(used))
        self.of, self.faces = used, [tuple(new[idx[l]]) for l in self.loops]
        self.uv = [uv.reshape(-1, 2)[l] for l in self.loops]


def points(ob):
    """Where the points are with all shapes mixed in, before any skeleton."""
    dg = bpy.context.evaluated_depsgraph_get()
    shown = [(m, m.show_viewport) for m in ob.modifiers]
    for m, _ in shown:
        m.show_viewport = False
    dg.update()
    me = ob.evaluated_get(dg).data
    v = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", v)
    for m, s in shown:
        m.show_viewport = s
    return v.reshape(-1, 3)


def picture(path, data=False):
    im = bpy.data.images.load(path)
    if data:
        im.colorspace_settings.name = "Non-Color"
    return im


def material(name, color=None, normal=None, orm=None, alpha=None, flat=None, rough=.6, metal=0.0, relief=1.0, cut=None, shine=.5, factor=None):
    """A material that glTF carries whole."""
    m = bpy.data.materials.new(name)
    m.use_nodes, m.use_fake_user = True, True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
    b.inputs["Specular IOR Level"].default_value = shine
    if flat:
        b.inputs["Base Color"].default_value = (*flat, 1)
    if color:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = picture(color)
        if factor is None:
            nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
        else:                                    # the exporter turns this into the material's base color factor
            x = nt.nodes.new("ShaderNodeMix")
            x.data_type, x.blend_type = "RGBA", "MULTIPLY"
            x.inputs["Factor"].default_value = 1
            for i in x.inputs:
                if i.name == "B" and i.type == "RGBA":
                    i.default_value = (*factor, 1)
            nt.links.new(t.outputs["Color"], next(i for i in x.inputs if i.name == "A" and i.type == "RGBA"))
            nt.links.new(next(o for o in x.outputs if o.type == "RGBA"), b.inputs["Base Color"])
        if alpha:
            if cut is not None:
                r = nt.nodes.new("ShaderNodeMath")
                r.operation = "GREATER_THAN"
                r.inputs[1].default_value = cut
                nt.links.new(t.outputs["Alpha"], r.inputs[0])
                nt.links.new(r.outputs[0], b.inputs["Alpha"])
            else:
                nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    if normal:
        t, k = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeNormalMap")
        t.image = picture(normal, True)
        k.inputs["Strength"].default_value = relief
        nt.links.new(t.outputs["Color"], k.inputs["Color"])
        nt.links.new(k.outputs["Normal"], b.inputs["Normal"])
    if orm:
        t, s = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeSeparateColor")
        t.image = picture(orm, True)
        nt.links.new(t.outputs["Color"], s.inputs["Color"])
        nt.links.new(s.outputs["Green"], b.inputs["Roughness"])
        nt.links.new(s.outputs["Blue"], b.inputs["Metallic"])
    return m


def mesh(name, V, faces, uv, mats, which=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in V], [], faces)
    lay = me.uv_layers.new(name="UVMap")
    lay.data.foreach_set("uv", np.concatenate(uv).ravel())
    for m in mats:
        me.materials.append(m)
    if which is not None:
        me.polygons.foreach_set("material_index", which)
    me.polygons.foreach_set("use_smooth", [smooth] * len(faces))
    me.validate()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


class Person:
    def __init__(self, who, pictures):
        from bl_ext.user_default.mpfb.services.humanservice import HumanService
        from bl_ext.user_default.mpfb.services.targetservice import TargetService
        from bl_ext.user_default.mpfb.services.clothesservice import ClothesService
        self.T, self.H, self.C, self.who, self.pics = TargetService, HumanService, ClothesService, who, pictures
        m = dict(who["body"])
        m["race"] = dict(who["origin"])
        self.base = HumanService.create_human(macro_detail_dict=m, scale=.1)
        for name, w in {**who["face"], **who.get("shape", {})}.items():             # "shape": the same for the rest of the body
            for s in (("l-", "r-") if not name.startswith("*") else ("",)):
                kind, t = name.lstrip("*").split("/")
                TargetService.load_target(self.base, os.path.join(TARGETS, kind, s + t + ".target.gz"), weight=w, name=f"face {s}{t}")
        from bl_ext.user_default.mpfb.entities.clothes.mhclo import Mhclo
        self.extra, self.clo = {}, {}
        for part, kind, name in (("eyes", "Eyes", "high-poly"), ("brows", "Eyebrows", who["brows"]), ("lashes", "Eyelashes", who["lashes"]), ("teeth", "Teeth", "teeth_base"), ("tongue", "Tongue", "tongue01")):
            folder = {"brows": "eyebrows", "lashes": "eyelashes"}.get(part, part)
            before, path = set(bpy.data.objects), os.path.join(ASSETS, folder, name, name + ".mhclo")
            HumanService.add_mhclo_asset(path, self.base, asset_type=kind, subdiv_levels=0, material_type="MAKESKIN", set_up_rigging=False)
            self.extra[part] = (set(bpy.data.objects) - before).pop()
            self.clo[part] = Mhclo()
            self.clo[part].load(path)
            self.clo[part].clothes = self.extra[part]
        self.mask = np.load(os.path.join(pictures, "hair_mask.npy"))

    def fitted(self, part):
        ob = self.extra[part]
        self.C.fit_clothes_to_human(ob, self.base, mhclo=self.clo[part])
        out = points(ob)
        if part == "lashes" and self.who.get("lash_length", 1) != 1:             # shorter: every point closer to the lid it grows on
            skin = points(self.base)
            if not hasattr(self, "lid"):
                d = np.linalg.norm(out[:, None] - skin[None], axis=2)
                self.lid = np.argsort(d, 1)[:, :4]
                w = 1 / np.maximum(np.take_along_axis(d, self.lid, 1), 1e-4) ** 2
                self.lid_w = (w / w.sum(1, keepdims=True))[:, :, None]
            root = (skin[self.lid] * self.lid_w).sum(1)
            out = root + (out - root) * self.who["lash_length"]
        return out

    def shape(self, mix):
        """The face with some of MakeHuman's face shapes added: body points and each part's points."""
        keys = self.base.data.shape_keys.key_blocks
        for name, w in mix.items():
            key = "unit " + name
            if key not in keys:
                path = next(p for d in ("faceunits", "visemes") for p in [os.path.join(ASSETS, "targets", d, name + ".target")] if os.path.exists(p))
                self.T.load_target(self.base, path, weight=0, name=key)
            keys[key].slider_min = -1            # a weight may be negative, and Blender holds it at the slider's end
            keys[key].value = w
        bpy.context.view_layer.update()
        out = {"body": points(self.base), **{p: self.fitted(p) for p in self.extra}}
        for name in mix:
            keys["unit " + name].value = 0
        return out

    def head(self):
        """Head, neck, eyes, teeth and hair as one object, plus both hands as another."""
        me = self.base.data
        rest = self.shape({})
        body = rest["body"]
        groups = {g.name: g.index for g in self.base.vertex_groups}
        real = np.array([any(g.group == groups["body"] for g in v.groups) for v in me.vertices])
        full = Part(self.base)
        cen_uv = np.array([u.mean(0) for u in full.uv])
        on = np.array([real[list(full.of[list(f)])].all() for f in full.faces])
        inside = lambda r: (cen_uv[:, 0] > r[0]) & (cen_uv[:, 0] < r[2]) & (1 - cen_uv[:, 1] > r[1]) & (1 - cen_uv[:, 1] < r[3])
        mid = np.array([body[full.of[list(f)]].mean(0) for f in full.faces])
        self.neck_z = body[np.unique(np.concatenate([full.of[list(f)] for f, k in zip(full.faces, on & inside(PLACES["head"][0])) if k]))][:, 2].min()
        head = Part(self.base, on & (inside(PLACES["head"][0]) | (mid[:, 2] > self.neck_z - .07) & (np.abs(mid[:, 0]) < .115)) & (mid[:, 2] > self.who.get("neck_cut", rest["eyes"][:, 2].mean() * .859) - .012 - .055 * np.clip((mid[:, 1] - rest["eyes"][:, 1].mean() - .075) / .05, 0, 1)))    # lower at the nape, which shows when leaning over
        tall = rest["eyes"][:, 2].mean() / 1.747   # against the captain
        grip = np.abs(mid[:, 0]) > .47 * tall
        if hasattr(self, "weights"):             # everything the hand and finger bones move, and a little wrist inside the cuff
            hand = self.weights[:, [i for i, b in enumerate(self.bones) if b.startswith("hand") or b.split("_")[0] in ("thumb", "index", "middle", "ring", "little")]].sum(1)
            grip = np.array([hand[full.of[list(f)]].max() > .04 for f in full.faces])
            for s in "LR":                       # and more wrist, so that a bent hand never shows its end
                e, w = self.joints["forearm_" + s][0], self.joints["hand_" + s][0]
                ax = (w - e) / np.linalg.norm(w - e)
                q = mid - w
                along = q @ ax
                bare = max(0, 1 - self.who.get("uniform", {}).get("cut", {}).get("sleeve", 1)) * np.linalg.norm(w - e)          # sleeves pushed up
                grip |= (along > -.060 * tall - bare) & (along < .03) & (np.linalg.norm(q - np.outer(along, ax), axis=1) < .06)
        hands = Part(self.base, on & grip & (mid[:, 2] > (.60 if hasattr(self, "weights") else .8) * tall))
        V, F, U, M, OF = [], [], [], [], []

        self.pieces, self.rest_all, self.hand_part = [], rest, hands

        def add(part, name, pts, uv, mat):
            self.pieces.append(("skin" if name == "body" else name, part, uv, mat, None))
            k = sum(len(v) for v in V)
            V.append(pts[part.of])
            F.extend(tuple(i + k for i in f) for f in part.faces)
            U.extend(uv)
            M.extend([mat] * len(part.faces))
            OF.append((name, part.of))
        on_head = lambda u: PLACES["head"][0][0] < u[:, 0].mean() and .17 < 1 - u[:, 1].mean() < .87
        add(head, "body", body, [move_uv("head" if on_head(u) else "neck", u) for u in head.uv], 0)
        for p, m in (("eyes", 0), ("teeth", 0), ("brows", 1), ("lashes", 2)):
            q = Part(self.extra[p])
            if p == "eyes":                      # the clear outer shell stays off: the eyeball itself is wet enough
                c = np.array([u.mean(0) for u in q.uv])
                q = Part(self.extra[p], ~((c[:, 0] > .82) & (c[:, 1] < .18)))
            add(q, p, rest[p], [move_uv(p, u) if m == 0 else u for u in q.uv], m)
        # hair in layers: the scalp's own faces, a little further out each time
        H, W = self.mask.shape
        look = lambda u: self.mask[np.clip(((1 - u[:, 1]) * H).astype(int), 0, H - 1), np.clip((u[:, 0] * W).astype(int), 0, W - 1)]
        hairy = np.array([look(u).max() > .12 and (u[:, 0] < (.892 if self.who.get("style", {}).get("kind", "short") not in ("short", "parted", "bald") else SCALP[2])).all() for u in head.uv])
        scalp = [f for f, h in zip(head.faces, hairy) if h]
        suv = [u for u, h in zip(head.uv, hairy) if h]
        P = body[head.of]
        nrm = np.zeros_like(P)
        for f in head.faces:
            a, b, c = P[f[0]], P[f[1]], P[f[-1]]
            for i in f:
                nrm[i] += np.cross(b - a, c - a)
        nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
        used = np.unique(np.concatenate([list(f) for f in scalp]))
        new = np.full(len(P), -1)
        new[used] = np.arange(len(used))
        thick = np.zeros(len(P))                 # the hair rises from nothing at its edge
        for f, u in zip(head.faces, head.uv):
            thick[list(f)] = look(u)
        near = {i: set() for i in used}
        for f in scalp:
            for i in f:
                near[i].update(f)
        for _ in range(2):
            thick = np.array([thick[list(near[i])].mean() * .5 + thick[i] * .5 if i in near else thick[i] for i in range(len(P))])
        thick = np.clip(thick[used] * 1.05, .10, 1)
        self.shells, self.lit, style = [], None, self.who.get("style")
        full_ = np.zeros(len(P))
        full_[used] = thick
        head.faces = [tuple(int(i) for i in f) for f in head.faces]
        long_ = bool(style) and style["kind"] not in ("short", "parted", "bald")
        eye = rest["eyes"].mean(0)

        def hidden(f, u):
            """What nobody sees needs no fine shape: the scalp under long hair, ears under a bob, and the inside of mouth and nose."""
            m = move_uv("head" if on_head(u) else "neck", u).mean(0)
            q = P[list(f)]
            ear = long_ and style["kind"] == "bob" and np.abs(q[:, 0]).min() > .066 and abs(q[:, 2].mean() - eye[2]) < .07
            return not 0 <= m[0] <= 1 or not 0 <= m[1] <= 1 or ear or long_ and min(full_[list(f)]) > .80
        head.hidden = [bool(hidden(f, u)) for f, u in zip(head.faces, head.uv)]
        if style:                                # longer hair stands on the skin; the head shapes move each strip by its root
            import hair
            hv, hn, hf, hu, root = hair.grow(P, head.faces, scalp, full_, rest["eyes"].mean(0), style)
            if self.who.get("beard"):
                import skin_places
                bv, bn, bf, bu, br = hair.beard(P, head.faces, skin_places.beard(skin_places.load()[0][head.of], self.who["beard"].get("kind", "full")), self.who["beard"], skin_places.load()[0][head.of])
                hf, hv, hn, hu, root = [*hf, *(tuple(int(i) + len(hv) for i in f) for f in bf)], np.concatenate([hv, bv]), np.concatenate([hn, bn]), [*hu, *bu], np.concatenate([root, br])
            at = sum(len(v) for v in V)
            V.append(hv)
            F.extend(tuple(int(i) + at for i in f) for f in hf)
            U.extend(hu)
            M.extend([3] * len(hf))
            OF.append(("body", head.of[root]))
            layer = type("Layer", (), {})()
            layer.of, layer.faces, layer.points, layer.normals, layer.sway = head.of[root], hf, hv, hn, getattr(hair.grow, "sway", None)
            self.pieces.append(("strips", layer, hu, 3, None))
        close = not style or style["kind"] == "short"            # clipped hair: layers over the whole scalp, and for a short cut the strips of the top grow out of them
        for k in range(LAYERS if close else 0):
            at = sum(len(v) for v in V)
            off = nrm[used] * (self.who["hair_length"] * (k + .4) / LAYERS * thick)[:, None]
            V.append(P[used] + off)
            F.extend(tuple(int(new[i]) + at for i in f) for f in scalp)
            U.extend(scalp_uv(k, u) for u in suv)
            M.extend([4 if style else 3] * len(scalp))
            OF.append(("body", head.of[used]))
            self.shells.append((at, len(used)))
            layer = type("Layer", (), {})()
            layer.used, layer.of, layer.faces = used, head.of[used], [tuple(int(new[i]) for i in f) for f in scalp]
            self.pieces.append(("hair", layer, [scalp_uv(k, u) for u in suv], 4 if style else 3, off))
        pic = lambda n: os.path.join(self.pics, n)
        skin = material("Skin", pic("color.jpg"), pic("normal.jpg"), pic("orm.jpg"))
        mats = [skin, material("Brows", pic("brows.png"), alpha=True, rough=.7), material("Lashes", pic("lashes.png"), alpha=True, rough=.6),
                material("Hair", pic("strands.png"), pic("strands_normal.jpg"), alpha=True, cut=.5, rough=.78, shine=.10) if style else material("Hair", pic("hair.png"), alpha=True, cut=.5, rough=.85)]
        if style and close:
            mats.append(material("HairClose", pic("hair.png"), alpha=True, cut=.5, rough=.85))
        self.mats, self.on_head = mats, body[head.of]
        ob = mesh("HeadPreview", np.concatenate(V), F, U, mats, M)
        self.of, self.rest = OF, np.concatenate(V)
        hob = mesh("HandsPreview", body[hands.of], hands.faces, [hand_uv(u) for u in hands.uv], [skin])
        self.hands_of = hands.of
        count = lambda o: sum(len(p.vertices) - 2 for p in o.data.polygons)
        print("TRIANGLES head", count(ob), "of which hair", (sum(len(f) - 2 for f in hf) if style else 0) + (LAYERS * sum(len(f) - 2 for f in scalp) if close else 0), "hands", count(hob), "neck bottom", round(self.neck_z, 3))
        return ob, hob


NAMES = {"pelvis": "hips", "spine_01": "spine", "spine_02": "spine", "spine_03": "chest", "neck_01": "neck", "head": "head", "clavicle": "shoulder", "upperarm": "upper_arm",
         "lowerarm": "forearm", "hand": "hand", "thigh": "thigh", "calf": "shin", "foot": "foot", "ball": "toes"}
FINGERS = ("thumb", "index", "middle", "ring", "pinky")


def shared(name):
    """MakeHuman's bone name to the one all our characters use."""
    base, side = (name[:-2], "_" + name[-1].upper()) if name[-2:] in ("_l", "_r") else (name, "")
    if base.split("_")[0] in FINGERS:
        return base.replace("pinky", "little") + side
    return NAMES.get(base, base) + side


def fit(p, out):
    """The skeleton, and everything tailor.py needs to cut clothes."""
    rig = p.H.add_builtin_rig(p.base, "game_engine")
    p.rig = rig
    me = p.base.data
    body = points(p.base)
    joints = {}
    for b in rig.data.bones:
        n = shared(b.name)
        if n not in joints and n != "Root":
            joints[n] = (np.array(b.head_local), np.array(b.tail_local))
    bones = list(joints)
    p.bones, p.joints = bones, joints
    col = {g.index: bones.index(shared(g.name)) for g in p.base.vertex_groups if shared(g.name) in joints and g.name in rig.data.bones}
    W = np.zeros((len(me.vertices), len(bones)))
    for v in me.vertices:
        for g in v.groups:
            if g.group in col:
                W[v.index, col[g.group]] += g.weight
    p.weights = W / np.maximum(W.sum(1, keepdims=True), 1e-9)
    group = lambda n: {v.index for v in me.vertices if any(g.group == p.base.vertex_groups[n].index for g in v.groups)}
    data = {}
    for key, n in (("tights", "helper-tights"), ("body", "body")):
        s = group(n)
        fs = [tuple(q.vertices) for q in me.polygons if all(i in s for i in q.vertices)]
        used = np.unique(np.concatenate(fs))
        new = np.full(len(body), -1)
        new[used] = np.arange(len(used))
        F = np.full((len(fs), 4), -1)
        for i, f in enumerate(fs):
            F[i, :len(f)] = new[list(f)]
        data[key], data[key + "_faces"], data[key + "_weights"] = body[used], F, p.weights[used]
    before = set(bpy.data.objects)               # the shoes: cloth falls over them too
    name = p.who.get("shoes", "shoes03")
    p.H.add_mhclo_asset(os.path.join(ASSETS, "clothes", name, name + ".mhclo"), p.base, asset_type="Clothes", subdiv_levels=0, material_type="MAKESKIN", set_up_rigging=False)
    shoe = (set(bpy.data.objects) - before).pop()
    q, P = Part(shoe), points(shoe)
    F = np.full((len(q.faces), 4), -1)
    for i, f in enumerate(q.faces):
        F[i, :len(f)] = f
    from mathutils.kdtree import KDTree
    kd = KDTree(len(data["body"]))
    for i, v in enumerate(data["body"]):
        kd.insert(v, i)
    kd.balance()
    data["shoes"], data["shoes_faces"], data["shoes_uv"] = P[q.of], F, np.concatenate(q.uv)
    data["shoes_weights"] = np.array([data["body_weights"][[i for _, i, _ in kd.find_n(v, 4)]].mean(0) for v in P[q.of]])
    bpy.data.objects.remove(shoe)
    if p.who.get("socks", {}).get("only"):       # at home, without shoes
        P, fs, uv, w = knit_foot(data, bones)
        data["shoes"], data["shoes_faces"], data["shoes_uv"], data["shoes_weights"] = P, np.array([list(f) + [-1] * (4 - len(f)) for f in fs]), np.concatenate(uv), w
    np.savez(os.path.join(out, "fit.npz"), cut=json.dumps(p.who["uniform"].get("cut", {})), bones=np.array(bones), joint_names=np.array(bones), joints=np.array([joints[b][0] for b in bones]), tails=np.array([joints[b][1] for b in bones]), **data)
    print("FIT", len(bones), "bones")


def studio(c):
    sc = bpy.context.scene
    look = lambda o, t: setattr(o, "rotation_euler", (Vector(t) - o.location).to_track_quat("-Z", "Y").to_euler())

    def light(p, e, size, col):
        l = bpy.data.lights.new("l", "AREA")
        l.energy, l.size, l.color = e, size, col
        o = bpy.data.objects.new("l", l)
        sc.collection.objects.link(o)
        o.location = Vector(c) + Vector(p)
        look(o, c)
    light((-1.1, -1.5, .8), 45, .9, (1, .95, .88))
    light((1.6, -1.0, .2), 14, 1.4, (.8, .88, 1))
    light((.8, 1.4, 1.0), 60, .7, (.85, .92, 1))
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.10, .115, .14, 1)
    sc.world = w
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    cam.data.clip_start = .02
    sc.collection.objects.link(cam)
    sc.camera = cam
    bpy.ops.preferences.addon_enable(module="cycles")
    P = bpy.context.preferences.addons["cycles"].preferences
    P.compute_device_type = "OPTIX"
    P.get_devices()
    for d in P.devices:
        d.use = d.type == "OPTIX"
    sc.render.engine, sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "CYCLES", "GPU", 96, True
    sc.cycles.transparent_max_bounces = 24
    sc.view_settings.view_transform = "AgX"

    def shot(path, at, to, lens, size=(900, 1100)):
        cam.location, cam.data.lens = at, lens
        look(cam, to)
        sc.render.resolution_x, sc.render.resolution_y = size
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
    return shot


SHAPES = {
    **{f"viseme_{v}": {f"viseme_{v}": 1} for v in "sil PP FF TH DD kk CH SS nn RR aa E I O U".split()},
    "blink": {"eyeBlinkLeft": 1, "eyeBlinkRight": 1},
    "smile": {"mouthSmileLeft": .85, "mouthSmileRight": .85, "cheekSquintLeft": 1, "cheekSquintRight": 1, "eyeSquintLeft": .30, "eyeSquintRight": .30},
    "frown": {"mouthFrownLeft": .9, "mouthFrownRight": .9, "browDownLeft": .20, "browDownRight": .20, "browInnerUp": -.20},
    "brows_up": {"browInnerUp": .8, "browOuterUpLeft": .9, "browOuterUpRight": .9},
    "brows_down": {"browDownLeft": .75, "browDownRight": .75, "browInnerUp": -.70}, "brows_worried": {"browInnerUp": 1, "mouthFrownLeft": .2, "mouthFrownRight": .2},
    "eyes_wide": {"eyeWideLeft": 1, "eyeWideRight": 1}, "squint": {"eyeSquintLeft": 1, "eyeSquintRight": 1},
    "look_left": {"eyeLookOutLeft": 1, "eyeLookInRight": 1}, "look_right": {"eyeLookInLeft": 1, "eyeLookOutRight": 1},
    "look_up": {"eyeLookUpLeft": 1, "eyeLookUpRight": 1}, "look_down": {"eyeLookDownLeft": 1, "eyeLookDownRight": 1}}
LOOK = {"look_left": (24, 0), "look_right": (-24, 0), "look_up": (0, -18), "look_down": (0, 20)}      # degrees the eyeballs turn


def arms_of(p, out):
    """Writes arms.npz: both arms from the shoulder to the fingertips, smoothed twice, with their place in the picture that `skin.py ... arms` makes."""
    full, body = Part(p.base), points(p.base)
    col = [i for i, b in enumerate(p.bones) if b.split("_")[0] in ("upper", "forearm", "hand", *FINGERS, "little")]
    groups = p.base.vertex_groups["body"].index
    real = np.array([any(g.group == groups for g in v.groups) for v in p.base.data.vertices])
    arm = p.weights[:, col].sum(1)
    q = Part(p.base, [real[full.of[list(f)]].all() and arm[full.of[list(f)]].mean() > .30 for f in full.faces])
    uv = [move_uv("hands" if u[:, 1].mean() < .4 else "arm_L" if u[:, 0].mean() > .4 else "arm_R", u, ARMS) for u in q.uv]
    V, F, U, W = finer(body[q.of], q.faces, uv, p.weights[q.of])
    V, F, U, W = finer(V, F, U, W)
    np.savez(os.path.join(out, "arms.npz"), V=V, F=np.array(F), uv=np.array(U), W=W, bones=np.array(p.bones), joints=np.array([p.joints[b][0] for b in p.bones]))
    print("ARMS", len(F) * 2, "triangles")


def finer(V, faces, uv=None, weights=None):
    """One smooth subdivision of loose arrays: points, faces, UVs, weights. The same faces always give the same order."""
    me = bpy.data.meshes.new("f")
    me.from_pydata([tuple(p) for p in V], [], faces)
    if uv is not None:
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.concatenate(uv).ravel())
    ob = bpy.data.objects.new("f", me)
    bpy.context.collection.objects.link(ob)
    if weights is not None:
        for k in range(weights.shape[1]):
            g = ob.vertex_groups.new(name=str(k))
            for i in np.flatnonzero(weights[:, k] > .002):
                g.add([int(i)], float(weights[i, k]), "REPLACE")
    m = ob.modifiers.new("s", "SUBSURF")
    m.levels = m.render_levels = 1
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    P = np.empty(len(ev.vertices) * 3)
    ev.vertices.foreach_get("co", P)
    res = [P.reshape(-1, 3)]
    if uv is not None:
        res.append([tuple(q.vertices) for q in ev.polygons])
        a = np.empty(len(ev.loops) * 2)
        ev.uv_layers[0].data.foreach_get("uv", a)
        a = a.reshape(-1, 2)
        res.append([a[list(q.loop_indices)] for q in ev.polygons])
        W = np.zeros((len(ev.vertices), weights.shape[1]))
        for v in ev.vertices:
            for g in v.groups:
                W[v.index, g.group] = g.weight
        res.append(W)
    bpy.data.objects.remove(ob)
    return res[0] if len(res) == 1 else res


def coarse(v, f, u, w, faces, deep):
    """Undo that subdivision for the faces that are hidden: each is one face again, with a point more where its neighbor is fine, so nothing gapes.
    Gives the arrays and which points are left."""
    at = np.concatenate([[0], np.cumsum([len(q) for q in faces])])
    shared = {}
    for q, d in zip(faces, deep):
        for a, b in zip(q, q[1:] + q[:1]):
            shared.setdefault((min(a, b), max(a, b)), []).append(d)
    F, U = [], []
    for i, (q, d) in enumerate(zip(faces, deep)):
        if not d:
            F += f[at[i]:at[i + 1]]
            U += u[at[i]:at[i + 1]]
            continue
        ring, corner = [], []
        for j in range(len(q)):
            part, pu = f[at[i] + j], u[at[i] + j]          # a corner, the middle of the next edge, the middle of the face, the middle of the edge before
            k = part.index(q[j])
            ring.append(q[j])
            corner.append(pu[k])
            if not all(shared[min(q[j], q[(j + 1) % len(q)]), max(q[j], q[(j + 1) % len(q)])]):
                ring.append(part[(k + 1) % 4])
                corner.append(pu[(k + 1) % 4])
        F.append(tuple(ring))
        U.append(np.array(corner))
    left = np.unique(np.concatenate([list(q) for q in F]))
    new = np.zeros(len(v), int)
    new[left] = np.arange(len(left))
    return v[left], [tuple(int(new[i]) for i in q) for q in F], U, w[left], left


def rims(F):
    """The points on open edges."""
    n = {}
    for f in F:
        for a, b in zip(f, f[1:] + f[:1]):
            n[min(a, b), max(a, b)] = n.get((min(a, b), max(a, b)), 0) + 1
    return {i for e, k in n.items() if k == 1 for i in e}


def hems(V, F, uv, W, thick=.0026, deep=.022):
    """Every open edge gets a rolled hem: cloth turns in, shows its thickness and runs back inside."""
    edges = {}
    for k, f in enumerate(F):
        for a in range(len(f)):
            edges.setdefault(tuple(sorted((f[a], f[(a + 1) % len(f)]))), []).append((k, a))
    rim = [(k, a) for ks in edges.values() if len(ks) == 1 for k, a in ks]
    N_ = np.zeros_like(V)
    for f in F:
        n = np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]])
        for i in f:
            N_[i] += n
    N_ /= np.linalg.norm(N_, axis=1, keepdims=True) + 1e-12
    back = {}                                    # from the edge into the cloth
    for k, a in rim:
        f = F[k]
        n = len(f)
        for i, j in ((f[a], f[a - 1]), (f[(a + 1) % n], f[(a + 2) % n])):
            back.setdefault(i, []).append(V[j] - V[i])
    rows, V2, W2 = {}, [V], [W]
    at = len(V)
    for i, ds in back.items():
        b = np.mean(ds, 0)
        b /= np.linalg.norm(b) + 1e-12
        b, n = b, N_[i]
        n = n - b * (n @ b)
        n /= np.linalg.norm(n) + 1e-12
        rows[i] = [at + q for q in range(3)]
        at += 3
        V2.append(np.stack([V[i] - n * thick * .5 - b * thick * .45, V[i] - n * thick, V[i] - n * thick * 1.15 + b * deep]))
        W2.append(np.repeat(W[i:i + 1], 3, 0))
    F2, uv2 = list(F), list(uv)
    for k, a in rim:
        f, u = F[k], uv[k]
        n = len(f)
        i, j, ui, uj, bi, bj = f[a], f[(a + 1) % n], u[a], u[(a + 1) % n], u[a - 1], u[(a + 2) % n]
        chain_i, chain_j = [i, *rows[i]], [j, *rows[j]]
        share = (0, .06, .12, .9)
        for q in range(3):
            F2.append((chain_j[q], chain_i[q], chain_i[q + 1], chain_j[q + 1]))
            uv2.append(np.stack([uj + (bj - uj) * share[q], ui + (bi - ui) * share[q], ui + (bi - ui) * share[q + 1], uj + (bj - uj) * share[q + 1]]))
    return np.concatenate(V2), F2, uv2, np.concatenate(W2)


def knit_foot(d, bones, off=.0018):
    """A pair of socks, or anything else that follows the grown foot or hand like a stocking: from the body of fit.npz. The toes lie in it as one. Returns points, faces, texture coordinates, weights."""
    V, F, W = d["body"], d["body_faces"], d["body_weights"]
    on = W[:, [k for k, b in enumerate(bones) if b.startswith(("foot", "toes"))]].sum(1)
    shin = W[:, [k for k, b in enumerate(bones) if b.startswith("shin")]].sum(1)
    inside = (on > .25) | (shin > .3) & (V[:, 2] < .21)
    fs = [[int(i) for i in f if i >= 0] for f in F]
    fs = [f for f in fs if inside[f].all()]
    used = np.unique(np.concatenate(fs))
    new = np.full(len(V), -1)
    new[used] = np.arange(len(used))
    fs, P, w = [tuple(int(i) for i in new[f]) for f in fs], V[used].copy(), W[used]
    E = np.unique(np.sort(np.array([(f[i], f[i - 1]) for f in fs for i in range(len(f))]), 1), axis=0)
    deg = np.bincount(E.ravel(), minlength=len(P))[:, None]
    toes = w[:, [k for k, b in enumerate(bones) if b.startswith("toes")]].sum(1)
    hull = P.copy()
    for side in (P[:, 0] > 0, P[:, 0] < 0):      # between the toes the knit goes straight across
        tip = np.flatnonzero(side & (toes > .5))
        if len(tip) < 8:
            continue
        for i in tip:
            row = tip[np.abs(P[tip, 1] - P[i, 1]) < .006]
            hull[i, 2] = P[i, 2] + .8 * (max(P[row, 2].max() - .25 * abs(P[i, 0] - P[row[P[row, 2].argmax()], 0]), P[i, 2]) - P[i, 2]) * (P[i, 2] > .012)
    P = hull
    for _ in range(14):
        a = np.zeros_like(P)
        np.add.at(a, E[:, 0], P[E[:, 1]])
        np.add.at(a, E[:, 1], P[E[:, 0]])
        k = np.clip(toes * 1.3, .06, 1)[:, None]
        P = P + (a / deg - P) * .5 * k
    n = np.zeros_like(P)
    for f in fs:
        for i in range(1, len(f) - 1):
            c = np.cross(P[f[i]] - P[f[0]], P[f[i + 1]] - P[f[0]])
            for q in (f[0], f[i], f[i + 1]):
                n[q] += c
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    rib = np.clip((P[:, 2] - .10) / .02, 0, 1)
    P = P + n * (off + .0008 * rib)[:, None]
    uv = [np.stack([P[list(f)][:, 0] + P[list(f)][:, 1], P[list(f)][:, 2] - P[list(f)][:, 1] * .7], 1) / .064 for f in fs]
    return P, fs, uv, w


def bind(ob, rig, W, bones):
    """At most four bones a point."""
    W = W.copy()
    top = np.argsort(-W, 1)[:, :4]
    keep = np.zeros_like(W)
    np.put_along_axis(keep, top, np.take_along_axis(W, top, 1), 1)
    keep[keep < .004] = 0
    keep /= np.maximum(keep.sum(1, keepdims=True), 1e-9)
    for k, n in enumerate(bones[:W.shape[1]]):
        on = np.flatnonzero(keep[:, k])
        if len(on):
            g = ob.vertex_groups.new(name=n)
            for i in on:
                g.add([int(i)], float(keep[i, k]), "REPLACE")
    ob.parent = rig
    ob.modifiers.new("rig", "ARMATURE").object = rig


def skeleton(joints, tails, bones):
    """The bones all our characters share, plus three in every finger."""
    PARENT = {"spine": "hips", "chest": "spine", "neck": "chest", "head": "neck"}
    J, T = dict(zip(bones, joints)), dict(zip(bones, tails))

    def parent(n):
        if n in PARENT or n == "hips":
            return PARENT.get(n)
        b, s = n[:-2], n[-2:]
        if n.startswith("Sway_"):
            return "head" if s == "01" else f"{b}{int(s) - 1:02d}"
        chain = {"shoulder": "chest", "upper_arm": "shoulder" + s, "forearm": "upper_arm" + s, "hand": "forearm" + s, "thigh": "hips", "shin": "thigh" + s, "foot": "shin" + s, "toes": "foot" + s}
        if b in chain:
            return chain[b]
        f, k = b.split("_")
        return f"hand{s}" if k == "01" else f"{f}_{int(k) - 1:02d}{s}"
    order = []
    while len(order) < len(bones):
        order += [n for n in bones if n not in order and (parent(n) is None or parent(n) in order)]
    arm = bpy.data.armatures.new("OfficerRig")
    rig = bpy.data.objects.new("OfficerRig", arm)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    nxt = {"hips": "spine", "spine": "chest", "chest": "neck", "neck": "head", "hand_L": "middle_01_L", "hand_R": "middle_01_R", "foot_L": "toes_L", "foot_R": "toes_R"}
    for n in order:
        b = arm.edit_bones.new(n)
        b.head, b.tail = J[n], J[nxt[n]] if n in nxt else T[n]
        if parent(n):
            b.parent = arm.edit_bones[parent(n)]
        b.roll = 0
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def bevelled(name, outline, height, project, mat, edge=.0008):
    """A metal badge with rounded edges: a flat outline (2D, metres) laid on cloth by project(point, lift)."""
    o = np.array(outline, float)
    d = np.roll(o, -1, 0) - np.roll(o, 1, 0)
    n = np.stack([d[:, 1], -d[:, 0]], 1)
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    if np.cross(o, np.roll(o, -1, 0)).sum() < 0:
        n = -n
    rows = [(0, -.001), (0, height - edge), (edge * .35, height - edge * .3), (edge, height)]
    V, F = [], []
    for inset, lift in rows:
        V += [project(q, lift) for q in o - n * inset]
    k = len(o)
    for r_ in range(len(rows) - 1):
        F += [(r_ * k + i, r_ * k + (i + 1) % k, (r_ + 1) * k + (i + 1) % k, (r_ + 1) * k + i) for i in range(k)]
    last = (len(rows) - 1) * k
    if name in ("b", "r"):                       # a bar: a ladder from end to end
        i, j = 0, k - 1
        while j - i > 1:
            F.append((last + i, last + i + 1, last + j - 1, last + j) if j - i > 2 else (last + i, last + i + 1, last + j))
            i, j = i + 1, j - 1
    else:
        F.append(tuple(last + i for i in range(k)))
    return np.array(V), F


def dress(p, folder, out):
    """Everything on one skeleton, ready for movement.py."""
    from mathutils.bvhtree import BVHTree
    fitd = np.load(os.path.join(folder, "fit.npz"), allow_pickle=True)
    bones = [str(b) for b in fitd["bones"]]
    J = dict(zip(bones, fitd["joints"]))
    joints, tails = [np.array(x) for x in fitd["joints"]], [np.array(x) for x in fitd["tails"]]
    for kind, part, *_ in p.pieces:              # a tail of hair hangs on a chain of bones, for the clips and for a game's physics
        if kind == "strips" and part.sway:
            way = part.sway[0][::2]
            for i in range(SWAY):
                bones, joints, tails = bones + [f"Sway_Tail_{i + 1:02d}"], joints + [way[i]], tails + [way[i + 1]]
    p.weights = np.pad(p.weights, ((0, 0), (0, len(bones) - p.weights.shape[1])))
    rig = skeleton(joints, tails, bones)
    pic = lambda n: os.path.join(p.pics, n)
    look, made, cloth = p.who["uniform"], [], {}
    wardrobe = next((w[9:] for w in sys.argv if w.startswith("wardrobe=")), p.pics)
    shared_pic = lambda n: os.path.join(wardrobe, n)

    def woven(name, key, color, fuzz=0.0):
        """Cloth from the shared gray pictures, in this person's color, with the soft light of its fibers at the edges."""
        m = material(name, shared_pic(key + "_color.jpg"), shared_pic(key + "_normal.jpg"), shared_pic(key + "_orm.jpg"), factor=[min(1, c / .62) for c in color])
        b = m.node_tree.nodes["Principled BSDF"]
        if fuzz:
            b.inputs["Sheen Weight"].default_value, b.inputs["Sheen Roughness"].default_value = fuzz, .5
            b.inputs["Sheen Tint"].default_value = (*[min(1, 2.2 * c + .06) for c in color], 1)
        return m
    leather = woven("Leather", "leather", look["leather"])
    metal = material("Insignia", flat=(.62, .42, .22), rough=.30, metal=1.0)
    cord = material("Trim", flat=look["trim"], rough=.55, metal=.35)
    for name, key, mat in (("Tunic", "tunic", woven("Tunic", "tunic", look["cloth"], .12)), ("Trousers", "trousers", woven("Trousers", "trousers", look["trousers"], .07))):
        d = dict(np.load(os.path.join(folder, key + "_shape.npz")))          # sew.py's finished garment
        V, F = d["V"], d["F"]
        cloth[key] = (V, [tuple(int(i) for i in f) for f in F], {"end": V, "fine": F, "weights": d["W"], "names": d["names"], "moves": d["moves"], "waist": d["waist"] if "waist" in d else 0})
        used = np.unique(F)
        new = np.full(len(V), -1)
        new[used] = np.arange(len(used))
        show = d["kind"] == 0
        order = np.r_[np.flatnonzero(show), np.flatnonzero(~show)]
        ob = mesh(name, V[used], [tuple(int(i) for i in new[F[i]]) for i in order], [d["uv"][i] for i in order], [mat, cord, *([woven("Shirt", "shirt", look["shirt"], .07)] if (d["kind"] == 2).any() else [])] if (~show).any() else [mat], [int(d["kind"][i]) for i in order])
        if len(ob.data.vertices) != len(used):
            raise SystemExit(name + ": points were lost")
        ob.shape_key_add(name="Basis")
        for n, q in zip(d["names"], d["moves"]):                        # folds that come with a bent joint
            ob.shape_key_add(name=str(n)).data.foreach_set("co", (V + q * np.clip(np.linalg.norm(q, axis=1, keepdims=True) / 8e-4 - 1, 0, 1))[used].ravel())
        bind(ob, rig, d["W"][used], bones)
        made.append(ob)
        if key == "trousers":
            legs = BVHTree.FromPolygons([tuple(v) for v in V], [tuple(int(i) for i in f) for f in F])
    # shoes: MakeHuman's, fitted to these feet
    from bl_ext.user_default.mpfb.entities.clothes.mhclo import Mhclo
    path = os.path.join(ASSETS, "clothes", p.who.get("shoes", "shoes03"), p.who.get("shoes", "shoes03") + ".mhclo")
    before = set(bpy.data.objects)
    p.H.add_mhclo_asset(path, p.base, asset_type="Clothes", subdiv_levels=0, material_type="MAKESKIN", set_up_rigging=False)
    shoe = (set(bpy.data.objects) - before).pop()
    P = points(shoe)
    q = Part(shoe)
    from mathutils.kdtree import KDTree
    body, bw = fitd["body"], fitd["body_weights"]
    kd = KDTree(len(body))
    for i, v in enumerate(body):
        kd.insert(v, i)
    kd.balance()
    near = [[i for _, i, _ in kd.find_n(P[j], 4)] for j in q.of]
    for s, t in ((1, "L"), (-1, "R")):           # the top of the shoe stays inside the trouser leg
        low, high = J["foot_" + t], J["shin_" + t]
        for i in np.flatnonzero((P[:, 0] * s > 0) & (P[:, 2] > .088)):        # laces and tongue stay as they are
            c = low + (high - low) * (P[i, 2] - low[2]) / (high[2] - low[2])
            d = (P[i] - c) * [1, 1, 0]
            far = np.linalg.norm(d)
            if far > 1e-5:
                for up in (0, .010, .020, .030):          # just under the hem, look a little higher
                    hit = legs.ray_cast(Vector(c + [0, 0, up]), Vector(d / far), .2)
                    if hit[0] is not None:
                        small = min(1, max(.02, hit[3] - .008 + up * .3) / far)
                        P[i] = c + d * (1 - (1 - small) * min(1, (P[i, 2] - .088) / .016))
                        break
    show = [k for k, f in enumerate(q.faces) if P[q.of][list(f)][:, 2].min() < .135]
    ob = mesh("Shoes", P[q.of], [q.faces[k] for k in show], [q.uv[k] for k in show], [leather])
    bind(ob, rig, np.array([bw[n].mean(0) for n in near]), bones)
    socks = p.who.get("socks")
    if not (socks or {}).get("only"):
        made.append(ob)
    else:
        bpy.data.objects.remove(ob)
    bpy.data.objects.remove(shoe)
    if socks:                                    # inside the shoes: a game that hides the node Shoes shows somebody in socks
        sv, sf, su, sw = knit_foot(fitd, bones)
        ob = mesh("Socks", sv, sf, su, [material("Socks", normal=shared_pic("weave.jpg"), flat=socks["color"], rough=.92)])
        bind(ob, rig, sw, bones)
        made.append(ob)
    belt_at = len(made)
    # belt: a strap that follows the draped waist, with its end drawn through a keeper, and loops of cloth that carry it
    TV, TF, td = cloth["tunic"]
    zw, fine, wt = float(td["waist"]), td["end"], td["weights"]
    near_ = (np.abs(fine[:, 2] - zw) < .024) & (np.abs(fine[:, 0]) < .24) & (wt[:, [i for i, b_ in enumerate(bones) if b_.startswith(("upper_arm", "forearm", "hand"))]].sum(1) < .2)
    ring = fine[near_]
    c = (ring[:, :2].max(0) + ring[:, :2].min(0)) / 2
    m = 128
    ang = np.linspace(0, 2 * np.pi, m, endpoint=False)
    a, rr = np.arctan2(ring[:, 1] - c[1], ring[:, 0] - c[0]) % (2 * np.pi), np.linalg.norm(ring[:, :2] - c, axis=1)
    close = np.abs((a[None] - ang[:, None] + np.pi) % (2 * np.pi) - np.pi) < .07
    rims = []
    for h in (-.021, 0, .021):                   # the strap leans as the cloth does: snug at both edges
        on = np.abs(ring[:, 2] - zw - h) < .009
        rad = np.array([np.percentile(rr[c_ & on], 85) if (c_ & on).any() else np.percentile(rr[c_], 85) for c_ in close]) + .0008
        for _ in range(8):
            rad = np.maximum(rad - .0004, (np.roll(rad, 1) + np.roll(rad, -1)) / 2 * .6 + rad * .4)
        rims.append(rad)
    lean = np.clip((rims[2] - rims[0]) / .042, -.35, .35)
    for _ in range(6):
        lean = (np.roll(lean, 1) + 2 * lean + np.roll(lean, -1)) / 4
    rad = np.max([rims[i] - lean * h for i, h in enumerate((-.021, 0, .021))], axis=0)
    sag = -.0035 * np.clip(-np.sin(ang), 0, 1) ** 2              # the buckle's weight
    at_ = [np.argsort(np.linalg.norm(TV - [c[0] + rad[i] * math.cos(g), c[1] + rad[i] * math.sin(g), zw], axis=1))[:10] for i, g in enumerate(ang)]
    around = np.array([wt[n].mean(0) for n in at_])              # the strap goes where the cloth under it goes, evenly across its width
    for _ in range(4):
        around = (np.roll(around, 1, 0) + around * 2 + np.roll(around, -1, 0)) / 4
    rim_ = lambda g: np.interp(g, np.r_[ang, 2 * np.pi], np.r_[rad, rad[0]], period=2 * np.pi)
    lean_ = lambda g: np.interp(g, np.r_[ang, 2 * np.pi], np.r_[lean, lean[0]], period=2 * np.pi)
    low_ = lambda g: np.interp(g, np.r_[ang, 2 * np.pi], np.r_[sag, sag[0]], period=2 * np.pi)
    on_belt = lambda g, lift, h: np.array([c[0] + (rim_(g) + lift + lean_(g) * h) * math.cos(g), c[1] + (rim_(g) + lift + lean_(g) * h) * math.sin(g), zw + low_(g) + h])
    weight_at = lambda g: around[int(round((g % (2 * np.pi)) / (2 * np.pi) * m)) % m]
    V, F, U, WB = [], [], [], []

    def strap(gs, prof, close=False, ends=False, uv0=0.0):
        """A band along the belt: prof is its cross section as (lift, height)."""
        k, at = len(prof), len(V)
        run_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.array(prof), axis=0), axis=1))]
        run_ /= run_[-1]
        V.extend(on_belt(g, o, h) for g in gs for o, h in prof)
        WB.extend(weight_at(g) for g in gs for _ in prof)
        n = len(gs)
        for i in range(n if close else n - 1):
            for j in range(k - 1):
                F.append((at + i * k + j, at + (i + 1) % n * k + j, at + (i + 1) % n * k + j + 1, at + i * k + j + 1))
                U.append(np.array([[.90 + .09 * run_[j_], uv0 + i_ / m * 2] for i_, j_ in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]))
        if ends:
            for i, flip in ((0, 1), (n - 1, -1)):
                F.append(tuple(at + i * k + j for j in range(k))[::-flip])
                U.append(np.array([[.945, .5]] * k))
    flatb = lambda lo, hi, half: [(lo, -half), (hi - .0016, -half), (hi - .0004, -half + .0013), (hi, -half + .0042), (hi, half - .0042), (hi - .0004, half - .0013), (hi - .0016, half), (lo, half)]
    strap(ang, flatb(-.004, .0042, .0205), close=True)
    gf = 1.5 * np.pi
    strap(np.linspace(gf + .15, gf + .86, 20), flatb(.0035, .0074, .0200), ends=True, uv0=.31)        # the tail, on his left of the buckle
    strap(np.linspace(gf + .40, gf + .475, 4), flatb(.0035, .0096, .0235), ends=True, uv0=.77)        # its keeper
    officer = look.get("cut", {}).get("belt", True)                         # belt, buckle, emblem and rank belong to the uniform
    ob = mesh("Belt", V, F, U, [leather])
    bind(ob, rig, np.array(WB), bones)
    made.append(ob)
    tree = BVHTree.FromPolygons([tuple(v) for v in fine], [tuple(int(i) for i in f) for f in td["fine"]])
    fw = td["weights"]
    kt = KDTree(len(TV))
    for i, v in enumerate(TV):
        kt.insert(v, i)
    kt.balance()

    def badge(name, shapes, mat=metal, fixed=None):
        V, F = [], []
        for vs, fs in shapes:
            F += [tuple(i + sum(len(v) for v in V) for i in f) for f in fs]
            V.append(vs)
        V = np.concatenate(V)
        ob = mesh(name, V, F, [np.array([[V[i][0] * 8, V[i][2] * 8] for i in f]) for f in F], [mat])
        ob.data.polygons.foreach_set("use_smooth", [len(f) == 4 for f in F])
        W = np.zeros((len(V), len(bones)))
        if fixed is not None:
            W[:, :len(fixed)] = fixed
        else:                                    # it moves and folds with the cloth round each point, so that parts next to each other stay together
            near = [kt.find_n(Vector(v), 40) for v in V]
            share = np.array([[math.exp(-((d - q[0][2]) / .008) ** 2) for _, _, d in q] for q in near])
            share /= share.sum(1, keepdims=True)
            near = np.array([[i for _, i, _ in q] for q in near])
            W = (fw[near] * share[:, :, None]).sum(1)
            ob.shape_key_add(name="Basis")
            for n, q in zip(td["names"], td["moves"]):
                go = (q[near] * share[:, :, None]).sum(1)
                if np.linalg.norm(go, axis=1).max() > 4e-4:
                    ob.shape_key_add(name=str(n)).data.foreach_set("co", (V + go).ravel())
        bind(ob, rig, W, bones)
        made.append(ob)

    def flat_on(o, n, across, up, high=100):
        """A badge, curved a little as the cloth under it is. It lies on the highest points, never in the folds; below 100, high lets the cloth rise round it a little."""
        n = n / np.linalg.norm(n)
        hits = []
        for a in np.linspace(-1, 1, 15):
            for b in np.linspace(-1, 1, 9):
                h = tree.ray_cast(Vector(o + across * a + up * b + n * .12), Vector(-n))
                if h[0] is not None:
                    hits.append((*(a, b), (np.array(h[0]) - o) @ n))
        H = np.array(hits)
        form = lambda a, b: np.stack([a, b, np.ones_like(a), a * a, a * b, b * b], -1)
        A_ = form(H[:, 0], H[:, 1])
        tilt = np.linalg.lstsq(A_, H[:, 2], rcond=None)[0]
        rise = np.percentile(H[:, 2] - A_ @ tilt, high) + .0004
        la, lu = np.linalg.norm(across), np.linalg.norm(up)
        return lambda q, lift: o + across * q[0] / la + up * q[1] / lu + n * (form(np.float64(q[0] / la), np.float64(q[1] / lu)) @ tilt + rise + lift)
    # a bar has points all along it, so that it can follow the cloth
    bar = lambda w, h, r: [(x, z) for x, z in rrect(w, h, r)[:6]] + [(x, h / 2) for x in np.linspace(w / 2 - r, r - w / 2, 9)[1:-1]] + [(x, z) for x, z in rrect(w, h, r)[6:18]] + [(x, -h / 2) for x in np.linspace(r - w / 2, w / 2 - r, 9)[1:-1]] + [(x, z) for x, z in rrect(w, h, r)[18:]]
    rrect = lambda w, h, r: [(sx * (w / 2 - r) + r * math.cos(t), sy * (h / 2 - r) + r * math.sin(t)) for sx, sy, t0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)) for t in np.radians(np.linspace(t0, t0 + 90, 6))]
    arch = lambda r0, r1: [(r1 * math.cos(t), r1 * math.sin(t)) for t in np.linspace(0, np.pi, 25)] + [(r0 * math.cos(t), r0 * math.sin(t)) for t in np.linspace(np.pi, 0, 25)]
    ez = float(J["upper_arm_L"][2]) - .085
    on = flat_on(np.array([.56 * float(J["upper_arm_L"][0]), -.1, ez]), np.array([.22, -1, .12]), np.array([.026, 0, 0]), np.array([0, 0, .016]), 85)
    badge("Emblem", [bevelled("a", arch(.0118, .0158), .0034, on, metal), bevelled("b", [(x, z - .0062) for x, z in bar(.052, .0040, .0019)], .0034, on, metal)])
    yb = c[1] - (rad[int(m * .75)] + .0056)
    plate = lambda q, lift: np.array([c[0] + q[0], yb - lift + (q[0] / .05) ** 2 * .002, zw + sag[int(m * .75)] + q[1]])
    badge("Buckle", [bevelled("p", rrect(.058, .048, .007), .0064, plate, metal, .0012),
                     bevelled("a", [(x, z - .002) for x, z in arch(.0085, .0115)], .0080, plate, metal, .0006), bevelled("b", [(x, z - .0075) for x, z in rrect(.036, .003, .0014)], .0080, plate, metal, .0006)], fixed=around[int(m * .75)])
    for n in range(1, 5 if look.get("cut", {}).get("sleeve", 1) > .9 else 1):       # rank: bars across the outside of both cuffs
        shapes = []
        for s in "LR":
            e, w = J["forearm_" + s], J["hand_" + s]
            ax = (w - e) / np.linalg.norm(w - e)
            th = J["index_01_" + s] - J["little_01_" + s]
            th = th - ax * (th @ ax)
            th /= np.linalg.norm(th)
            out_ = np.cross(th, ax) * (1 if s == "L" else -1)
            if out_[0] * (1 if s == "L" else -1) < 0:
                out_ = -out_
            mid = w - ax * (.0015 + .0088 * n)

            lay = flat_on(mid, out_, th * .015, ax * .0040)
            shapes.append(bevelled("r", bar(.030, .0052, .0024), .0018, lay, metal, .0007))
        badge(f"RankBar_{n}", shapes)
    if not officer:
        for o in made[belt_at:]:
            bpy.data.objects.remove(o)
        del made[belt_at:]
    if p.who.get("wears"):
        import garments
        made += garments.dress(p.who["wears"], dict(J=J, bones=bones, rig=rig, mesh=mesh, bind=bind, hems=hems, cloth=cloth, eyes=p.rest_all["eyes"], head=p.on_head))
    # head and hands
    hw = np.zeros(len(bones))
    hw[bones.index("head")] = 1
    parts, V, F, U, M, W = p.pieces, [], [], [], [], []
    shapes = {n: p.shape(x) for n, x in SHAPES.items()}
    rest = p.rest_all
    turn = {}
    for n, (yaw, pitch) in LOOK.items():
        a, b = math.radians(yaw), math.radians(pitch)
        Rz = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
        Rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
        turn[n] = Rz @ Rx
    D, lit = {n: [] for n in SHAPES}, None
    for kind, part, uv, mat, offs in parts:
        if kind == "skin":
            v, f, u, w = finer(rest["body"][part.of], part.faces, uv, p.weights[part.of])
            smooth_skin = v[:len(part.of)]       # the hair stands on the skin as it ends up
            fine_ = v
            v, f, u, w, left = coarse(v, f, u, w, part.faces, part.hidden)
            print("HIDDEN", sum(part.hidden), "of", len(part.hidden), "faces of the head are never seen")
            for n in SHAPES:
                D[n].append((finer(shapes[n]["body"][part.of], part.faces) - fine_)[left])
        elif kind == "hair":
            v, f, u = smooth_skin[part.used] + offs * (1 + .0006 / np.maximum(np.linalg.norm(offs, axis=1, keepdims=True), 1e-5)), part.faces, uv
            w = np.tile(hw, (len(v), 1))
            for n in SHAPES:
                D[n].append((shapes[n]["body"] - rest["body"])[part.of])
        elif kind == "strips":
            v, f, u = part.points, part.faces, uv
            w = np.tile(hw, (len(v), 1))
            if part.sway:
                _, a, far = part.sway
                x, at_ = np.clip(far * SWAY - .5, -.5, SWAY - 1), np.arange(a, a + len(far))
                low = np.floor(x).astype(int)
                w[at_] = 0
                first = bones.index("Sway_Tail_01")
                w[at_, np.where(low < 0, bones.index("head"), first + np.maximum(low, 0))] += 1 - (x - low)
                w[at_, first + np.minimum(low + 1, SWAY - 1)] += x - low
            lit = (sum(len(x) for x in V), part.normals)
            for n in SHAPES:
                D[n].append((shapes[n]["body"] - rest["body"])[part.of])
        else:
            v, f, u, w = rest[kind][part.of], part.faces, uv, np.tile(hw, (len(part.of), 1))
            for n in SHAPES:
                e = shapes[n][kind][part.of] - v
                if kind == "eyes" and n in turn:
                    e = np.zeros_like(v)
                    for side in (v[:, 0] > 0, v[:, 0] <= 0):
                        o = (v[side].max(0) + v[side].min(0)) / 2
                        e[side] = (v[side] - o) @ turn[n].T + o - v[side]
                elif kind == "eyes":
                    e = np.zeros_like(v)
                D[n].append(e)
        k = sum(len(x) for x in V)
        V.append(v)
        F += [tuple(int(i) + k for i in q) for q in f]
        U += list(u)
        M += [mat] * len(f)
        W.append(w)
    V = np.concatenate(V)
    head = mesh(p.who["species"] + "_Head", V, F, U, p.mats, M)
    head.shape_key_add(name="Basis")
    for n in SHAPES:
        d = np.concatenate(D[n])
        d *= np.clip(np.linalg.norm(d, axis=1, keepdims=True) / 1.2e-4 - 1, 0, 1)
        head.shape_key_add(name=n).data.foreach_set("co", (V + d).ravel())
    if lit:                                      # long hair is lit like the round head under it
        N_ = np.zeros((len(V), 3))
        N_[lit[0]:lit[0] + len(lit[1])] = lit[1]
        head.data.normals_split_custom_set_from_vertices([tuple(x) for x in N_])
    bind(head, rig, np.concatenate(W), bones)
    from head_model import clip, talk
    bpy.context.scene.render.fps = 30
    clip(head, "Mouth_Talk", talk())
    clip(head, "Blink", {"blink": [(1, 0), (60, 0), (62, 1), (63, 1), (66, 0), (96, 0)]})
    h = p.hand_part
    v, f, u, w = finer(rest["body"][h.of], h.faces, [hand_uv(x) for x in h.uv], p.weights[h.of]) if p.who.get("fine_hands", True) else (rest["body"][h.of], h.faces, [hand_uv(x) for x in h.uv], p.weights[h.of])
    which, mats = [0] * len(f), [p.mats[0]]
    if p.who.get("built_hand"):                  # one of them was lost, and built again
        import built_hand
        ask = {"side": "L", **built_hand.COLORS, **p.who["built_hand"]}
        mine = [bool((v[list(q)].mean(0)[0] > 0) == (ask["side"] == "L")) for q in f]
        keep, lost = [i for i, k in enumerate(mine) if not k], [i for i, k in enumerate(mine) if k]
        old = np.unique(np.concatenate([list(f[i]) for i in lost]))
        new = np.full(len(v), -1)
        new[old] = np.arange(len(old))
        bv, bf, bw_, bm = built_hand.build(v[old], [tuple(int(new[i]) for i in f[k]) for k in lost], w[old], bones, J, ask["side"])
        stay = np.unique(np.concatenate([list(f[i]) for i in keep]))
        new[:] = -1
        new[stay] = np.arange(len(stay))
        f, u = [tuple(int(new[i]) for i in f[k]) for k in keep] + [tuple(i + len(stay) for i in q) for q in bf], [u[k] for k in keep] + [np.stack([bv[list(q)][:, 0], bv[list(q)][:, 2]], 1) * 9 for q in bf]
        v, w = np.concatenate([v[stay], bv]), np.concatenate([w[stay], bw_])
        which = [0] * len(keep) + [1 + k for k in bm]
        mats += [material("Hand_Grip", normal=shared_pic("leather_normal.jpg"), flat=ask["grip"], rough=.62, relief=.6), material("Hand_Shell", flat=ask["shell"], rough=.34), material("Hand_Metal", flat=ask["metal"], rough=.28, metal=1.0)]
    if p.who.get("bandage"):                     # a strip of gauze round wrist and palm, in turns that overlap
        t = p.who["bandage"]
        by = {n: w[:, [k for k, b in enumerate(bones) if b == n + t]].sum(1) for n in ("hand_", "forearm_")}
        at, way = J["hand_" + t], J["middle_01_" + t] - J["hand_" + t]
        long = np.linalg.norm(way)
        s_ = (v - at) @ way / long ** 2          # 0 at the wrist, 1 at the knuckles
        on = (by["hand_"] + by["forearm_"] > .60) & (s_ > -.42) & (s_ < .86)
        gf = [q for q in f if on[list(q)].all()]
        keep_ = np.unique(np.concatenate([list(q) for q in gf]))
        new = np.full(len(v), -1)
        new[keep_] = np.arange(len(keep_))
        gv, gf, gu, gw = finer(v[keep_], [tuple(int(new[i]) for i in q) for q in gf], [np.zeros((len(q), 2)) for q in gf], w[keep_])
        n_ = np.zeros_like(gv)
        for q in gf:
            for i in range(1, len(q) - 1):
                c = np.cross(gv[q[i]] - gv[q[0]], gv[q[i + 1]] - gv[q[0]])
                for z_ in (q[0], q[i], q[i + 1]):
                    n_[z_] += c
        n_ /= np.linalg.norm(n_, axis=1, keepdims=True) + 1e-12
        d_ = gv - at
        ax = way / long
        e1 = np.cross(ax, [0, 1, 0]) / np.linalg.norm(np.cross(ax, [0, 1, 0]))
        e2 = np.cross(ax, e1)
        ang_ = np.arctan2(d_ @ e2, d_ @ e1)
        turn_ = (d_ @ ax / .011 + .55 * np.sin(ang_ + .6) + .25 * np.sin(2 * ang_)) % 1
        gv = gv + n_ * (.0019 + .0011 * np.minimum(turn_ / .8, (1 - turn_) / .2))[:, None]
        gu = [np.stack([gv[list(q)] @ e1 + gv[list(q)] @ e2, gv[list(q)] @ ax], 1) / .05 for q in gf]
        ob = mesh("Bandage_" + t, gv, gf, gu, [material("Gauze", normal=shared_pic("weave.jpg"), flat=(.66, .62, .54), rough=.95, relief=1.3)])
        bind(ob, rig, gw, bones)
        made.append(ob)
    hands = mesh("Hands", v, f, u, mats, which)
    if len(mats) > 1:                            # the plates have edges, skin has none
        hands.data.set_sharp_from_angle(angle=math.radians(38))
        hard = {tuple(sorted(e)) for q in hands.data.polygons if q.material_index > 1 for e in q.edge_keys}
        for e in hands.data.edges:
            e.use_edge_sharp = e.use_edge_sharp and tuple(sorted(e.vertices)) in hard
    bind(hands, rig, w, bones)
    made += [head, hands]
    # where tools and weapons go: +Z (glTF) along the hand, +Y towards the thumb
    from mathutils import Matrix
    for s in "LR":
        w, i, l, mid = J["hand_" + s], J["index_01_" + s], J["little_01_" + s], J["middle_01_" + s]
        z = (mid - w) / np.linalg.norm(mid - w)
        y = i - l
        y = y - z * (y @ z)
        y /= np.linalg.norm(y)
        x = np.cross(y, z)
        palm = -x if s == "L" else x
        at = w + (mid - w) * .82 + palm * .030
        mark = bpy.data.objects.new(f"Hand_{s}", None)
        bpy.context.collection.objects.link(mark)
        mark.empty_display_size = .05
        # Blender's own axes for a marker whose glTF axes are x, y, z
        M4 = Matrix((( x[0], -z[0], y[0], at[0]), (x[1], -z[1], y[1], at[1]), (x[2], -z[2], y[2], at[2]), (0, 0, 0, 1)))
        mark.parent, mark.parent_type, mark.parent_bone = rig, "BONE", "hand_" + s
        bpy.context.view_layer.update()
        mark.matrix_world = M4
    count = {o.name: sum(len(q.vertices) - 2 for q in o.data.polygons) for o in made}
    print("TRIANGLES", count, "all", sum(count.values()))
    lowest = min(min(v.co.z for v in o.data.vertices) for o in made)
    print("lowest point", round(lowest, 4))
    for o in list(bpy.data.objects):
        if o not in made and o is not rig and not o.name.startswith("Hand_"):
            bpy.data.objects.remove(o)
    rig.location.z = -lowest
    bpy.ops.object.select_all(action="DESELECT")
    for o in (rig, *rig.children_recursive):
        o.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, "person.blend"))
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=False, export_animations=True, export_animation_mode="NLA_TRACKS", export_yup=True, export_morph=True, export_morph_normal=False,
                              export_image_format="AUTO", export_jpeg_quality=88, export_skins=True, export_def_bones=False, export_try_sparse_sk=True)
    print("SAVED", out, round(os.path.getsize(out) / 2 ** 20, 1), "MB")


if __name__ == "__main__":
    who_file, out, *words = sys.argv[sys.argv.index("--") + 1:]
    who = json.load(open(who_file, encoding="utf8"))
    start()
    p = Person(who, os.path.join(out, "skin"))
    if "fit" in words:
        fit(p, out)
        sys.exit()
    if "arms" in words:                          # the arms from the shoulders on, fine enough to be seen from their owner's eyes: for first_person.py
        fit(p, out)
        arms_of(p, out)
        sys.exit()
    if "build" in words:
        fit(p, out)
        p.head()
        dress(p, out, words[words.index("build") + 1])
        sys.exit()
    head, hands = p.head()
    e = p.fitted("eyes").mean(0)
    shot = studio(e)
    if "head" in words:
        p.base.hide_render = True
        for o in p.extra.values():
            o.hide_render = True
        shot(os.path.join(out, "t_face.png"), e + np.array([-.16, -1.0, .02]), e + np.array([0, 0, -.03]), 95)
        shot(os.path.join(out, "t_close.png"), e + np.array([.22, -.42, .02]), e + np.array([0, .02, -.02]), 85)
        shot(os.path.join(out, "t_side.png"), e + np.array([-.95, .1, .12]), e + np.array([0, .08, 0]), 85)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "head.blend"))
