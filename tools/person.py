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
          "neck": ((.10, .018, .67, .242), False, (0, 3410, 1746, 686)),
          "eyes": ((0, 0, 1, 1), False, (2480, 2184, 796, 796)), "teeth": ((0, 0, 1, 1), False, (3300, 2184, 796, 796))}
SCALP, LAYERS = (.632, .172, .868, .866), 8


def move_uv(part, uv):
    (l, t, r, b), turned, (x, y, w, h) = PLACES[part]
    a, c = (uv[:, 0] - l) / (r - l), (1 - uv[:, 1] - t) / (b - t)
    if turned:
        a, c = c, a
    return np.stack([(x + a * w) / N, 1 - (y + c * h) / N], 1)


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


def material(name, color=None, normal=None, orm=None, alpha=None, flat=None, rough=.6, metal=0.0, relief=1.0, cut=None, tint=None, shine=.5):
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
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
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
        for name, w in who["face"].items():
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
        return points(ob)

    def shape(self, mix):
        """The face with some of MakeHuman's face shapes added: body points and each part's points."""
        keys = self.base.data.shape_keys.key_blocks
        for name, w in mix.items():
            key = "unit " + name
            if key not in keys:
                path = next(p for d in ("faceunits", "visemes") for p in [os.path.join(ASSETS, "targets", d, name + ".target")] if os.path.exists(p))
                self.T.load_target(self.base, path, weight=0, name=key)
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
                grip |= (along > -.060 * tall) & (along < .03) & (np.linalg.norm(q - np.outer(along, ax), axis=1) < .06)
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
        hairy = np.array([look(u).max() > .12 and (u[:, 0] < (.892 if self.who.get("style") else SCALP[2])).all() for u in head.uv])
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
        if style:                                # longer hair stands on the skin; the head shapes move each strip by its root
            import hair
            full_ = np.zeros(len(P))
            full_[used] = thick
            hv, hn, hf, hu, root = hair.grow(P, head.faces, scalp, full_, rest["eyes"].mean(0), style)
            at = sum(len(v) for v in V)
            V.append(hv)
            F.extend(tuple(int(i) + at for i in f) for f in hf)
            U.extend(hu)
            M.extend([3] * len(hf))
            OF.append(("body", head.of[root]))
            layer = type("Layer", (), {})()
            layer.of, layer.faces, layer.points, layer.normals = head.of[root], hf, hv, hn
            self.pieces.append(("strips", layer, hu, 3, None))
        for k in range(0 if style else LAYERS):
            at = sum(len(v) for v in V)
            off = nrm[used] * (self.who["hair_length"] * (k + .4) / LAYERS * thick)[:, None]
            V.append(P[used] + off)
            F.extend(tuple(int(new[i]) + at for i in f) for f in scalp)
            U.extend(scalp_uv(k, u) for u in suv)
            M.extend([3] * len(scalp))
            OF.append(("body", head.of[used]))
            self.shells.append((at, len(used)))
            layer = type("Layer", (), {})()
            layer.used, layer.of, layer.faces = used, head.of[used], [tuple(int(new[i]) for i in f) for f in scalp]
            self.pieces.append(("hair", layer, [scalp_uv(k, u) for u in suv], 3, off))
        pic = lambda n: os.path.join(self.pics, n)
        skin = material("Skin", pic("color.jpg"), pic("normal.jpg"), pic("orm.jpg"))
        mats = [skin, material("Brows", pic("brows.png"), alpha=True, rough=.7), material("Lashes", pic("lashes.png"), alpha=True, rough=.6),
                material("Hair", pic("strands.png"), pic("strands_normal.jpg"), alpha=True, cut=.5, rough=.68, shine=.2) if style else material("Hair", pic("hair.png"), alpha=True, cut=.5, rough=.85)]
        self.mats, self.on_head = mats, body[head.of]
        ob = mesh("HeadPreview", np.concatenate(V), F, U, mats, M)
        self.of, self.rest = OF, np.concatenate(V)
        hob = mesh("HandsPreview", body[hands.of], hands.faces, [move_uv("hands", u) for u in hands.uv], [skin])
        self.hands_of = hands.of
        count = lambda o: sum(len(p.vertices) - 2 for p in o.data.polygons)
        print("TRIANGLES head", count(ob), "of which hair", 2 * len(hf) if style else LAYERS * sum(len(f) - 2 for f in scalp), "hands", count(hob), "neck bottom", round(self.neck_z, 3))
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
    """The skeleton, and everything uniform.py needs to cut clothes."""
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
    "smile": {"mouthSmileLeft": .85, "mouthSmileRight": .85, "cheekSquintLeft": .5, "cheekSquintRight": .5},
    "frown": {"mouthFrownLeft": .9, "mouthFrownRight": .9, "browDownLeft": .25, "browDownRight": .25},
    "brows_up": {"browInnerUp": .8, "browOuterUpLeft": .9, "browOuterUpRight": .9},
    "brows_down": {"browDownLeft": 1, "browDownRight": 1}, "brows_worried": {"browInnerUp": 1, "mouthFrownLeft": .2, "mouthFrownRight": .2},
    "eyes_wide": {"eyeWideLeft": 1, "eyeWideRight": 1}, "squint": {"eyeSquintLeft": 1, "eyeSquintRight": 1},
    "look_left": {"eyeLookOutLeft": 1, "eyeLookInRight": 1}, "look_right": {"eyeLookInLeft": 1, "eyeLookOutRight": 1},
    "look_up": {"eyeLookUpLeft": 1, "eyeLookUpRight": 1}, "look_down": {"eyeLookDownLeft": 1, "eyeLookDownRight": 1}}
LOOK = {"look_left": (24, 0), "look_right": (-24, 0), "look_up": (0, -18), "look_down": (0, 20)}      # degrees the eyeballs turn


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


def bind(ob, rig, W, bones):
    """At most four bones a point."""
    W = W.copy()
    top = np.argsort(-W, 1)[:, :4]
    keep = np.zeros_like(W)
    np.put_along_axis(keep, top, np.take_along_axis(W, top, 1), 1)
    keep[keep < .004] = 0
    keep /= np.maximum(keep.sum(1, keepdims=True), 1e-9)
    for k, n in enumerate(bones):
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
    F.append(tuple((len(rows) - 1) * k + i for i in range(k)))
    return np.array(V), F


def dress(p, folder, out):
    """Everything on one skeleton, ready for movement.py."""
    from mathutils.bvhtree import BVHTree
    fitd = np.load(os.path.join(folder, "fit.npz"), allow_pickle=True)
    bones = [str(b) for b in fitd["bones"]]
    J = dict(zip(bones, fitd["joints"]))
    rig = skeleton(fitd["joints"], fitd["tails"], bones)
    pic = lambda n: os.path.join(p.pics, n)
    piece_mat = lambda n, k: material(n, pic(k + "_color.jpg"), pic(k + "_normal.jpg"), pic(k + "_orm.jpg"))
    tunic_mat, trouser_mat, leather = piece_mat("Tunic", "tunic"), piece_mat("Trousers", "trousers"), piece_mat("Leather", "leather")
    metal = material("Insignia", flat=(.62, .42, .22), rough=.30, metal=1.0)
    made, cloth = [], {}
    for name, key, mat in (("Tunic", "tunic", tunic_mat), ("Trousers", "trousers", trouser_mat)):
        d = np.load(os.path.join(folder, key + ".npz"))
        F = [tuple(int(i) for i in f if i >= 0) for f in d["faces"]]
        nl = max(max(f) for f in F) + 1
        uv, k = [], 0
        for f in F:
            uv.append(d["uv"][k:k + len(f)])
            k += len(f)
        V, W = d["end"][:nl], d["weights"]
        cloth[key] = (V, F, d)
        if key == "tunic":                       # the skirt goes with the thighs, so a raised knee lifts it
            top = float(J["thigh_L"][2])
            ease = lambda x: (lambda q: q * q * (3 - 2 * q))(np.clip(x, 0, 1))
            leg = (ease((top + .05 - V[:, 2]) / .17) * (np.abs(V[:, 0]) < .30))[:, None]
            left = ease((V[:, 0] + .07) / .14)
            skirt = np.zeros_like(W)
            skirt[:, bones.index("thigh_L")], skirt[:, bones.index("thigh_R")] = left, 1 - left
            W = W * (1 - leg) + skirt * leg
        if key == "trousers":                    # an even hem: a little higher over the shoe than at the heel, and clear of the shoe
            V, W, edge = V.copy(), W.copy(), rims(F)
            n = np.zeros_like(V)                 # tucked in under the skirt, so nothing comes through it when sitting
            for f in F:
                n[list(f)] += np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]])
            n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
            V -= n * .014 * np.clip((V[:, 2] - cloth["tunic"][0][np.abs(cloth["tunic"][0][:, 0]) < .27][:, 2].min() - .02) / .08, 0, 1)[:, None]
            crotch = np.abs(V[:, 0]) < .03
            top_ = float(J["thigh_L"][2])        # the hips of the trousers bend exactly as the skirt does
            soft = lambda x: (lambda q: q * q * (3 - 2 * q))(np.clip(x, 0, 1))
            leg_, left_ = soft((top_ + .05 - V[:, 2]) / .17)[:, None], soft((V[:, 0] + .07) / .14)
            same = np.zeros_like(W)
            same[:, bones.index("thigh_L")], same[:, bones.index("thigh_R")], same[:, bones.index("hips")] = left_ * leg_[:, 0], (1 - left_) * leg_[:, 0], 1 - leg_[:, 0]
            high = (soft((V[:, 2] - top_ + .16) / .08) * ~crotch)[:, None]
            W = W * (1 - high) + same * high
            for s, t in ((1, "L"), (-1, "R")):
                on = np.flatnonzero((V[:, 0] * s > 0) & (V[:, 2] < .24))
                low = np.array([i for i in on if i in edge])
                c = V[low].mean(0)
                a, h = np.arctan2(V[low, 0] - c[0], c[1] - V[low, 1]), V[low, 2]
                o = np.argsort(a)
                turn_ = np.arctan2(V[on, 0] - c[0], c[1] - V[on, 1])
                was = np.interp(turn_, a[o], h[o], period=2 * np.pi)
                want = .060 + .023 * np.cos(turn_)
                near = np.clip((.24 - V[on, 2]) / (.24 - was), 0, 1)
                V[on, 2] += (want - was) * near ** 1.5
                V[on, 1] -= .020 * np.clip(np.cos(turn_), 0, 1) * near ** 2
                shin = np.zeros_like(W[0])
                shin[bones.index("shin_" + t)] = 1
                k_ = np.clip((.30 - V[on, 2]) / .12, 0, 1)[:, None]
                W[on] = W[on] * (1 - k_) + shin * k_
        if key == "trousers":                    # above the belt nothing of them ever shows
            keep = [i for i, f in enumerate(F) if V[list(f)][:, 2].min() < float(cloth["tunic"][2]["waist"]) - .03]
            F, uv = [F[i] for i in keep], [uv[i] for i in keep]
        if key == "trousers":
            legs = BVHTree.FromPolygons([tuple(v) for v in V], [tuple(f) for f in F])
        V, F, uv, W = hems(V, F, uv, W)
        used = np.unique(np.concatenate([list(f) for f in F]))
        new = np.full(len(V), -1)
        new[used] = np.arange(len(used))
        ob = mesh(name, V[used], [tuple(int(new[i]) for i in f) for f in F], uv, [mat])
        bind(ob, rig, W[used], bones)
        made.append(ob)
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
        for i in np.flatnonzero((P[:, 0] * s > 0) & (P[:, 2] > .050)):
            c = low + (high - low) * (P[i, 2] - low[2]) / (high[2] - low[2])
            d = (P[i] - c) * [1, 1, 0]
            far = np.linalg.norm(d)
            if far > 1e-5:
                for up in (0, .010, .020, .030):          # just under the hem, look a little higher
                    hit = legs.ray_cast(Vector(c + [0, 0, up]), Vector(d / far), .2)
                    if hit[0] is not None:
                        P[i] = c + d * min(1, max(.02, hit[3] - .008 + up * .3) / far)
                        break
    show = [k for k, f in enumerate(q.faces) if P[q.of][list(f)][:, 2].min() < .135]
    ob = mesh("Shoes", P[q.of], [q.faces[k] for k in show], [q.uv[k] for k in show], [leather])
    bind(ob, rig, np.array([bw[n].mean(0) for n in near]), bones)
    made.append(ob)
    bpy.data.objects.remove(shoe)
    belt_at = len(made)
    # belt: a strap that follows the draped waist
    TV, TF, td = cloth["tunic"]
    zw = float(td["waist"])
    fine = td["end"]
    ring = fine[(np.abs(fine[:, 2] - zw) < .026) & (np.abs(fine[:, 0]) < .24)]
    c = ring[:, :2].mean(0)
    m = 96
    ang = np.linspace(0, 2 * np.pi, m, endpoint=False)
    a, rr = np.arctan2(ring[:, 1] - c[1], ring[:, 0] - c[0]) % (2 * np.pi), np.linalg.norm(ring[:, :2] - c, axis=1)
    rad = np.array([np.percentile(rr[np.abs((a - g + np.pi) % (2 * np.pi) - np.pi) < .10], 85) for g in ang])
    for _ in range(6):
        rad = np.maximum(rad, (np.roll(rad, 1) + np.roll(rad, -1)) / 2 * .5 + rad * .5)
    prof = [(-.004, -.0205), (.0014, -.0205), (.0030, -.0190), (.0034, -.016), (.0034, .016), (.0030, .0190), (.0014, .0205), (-.004, .0205)]
    V = np.array([[c[0] + (rad[i] + o) * math.cos(g), c[1] + (rad[i] + o) * math.sin(g), zw + h] for i, g in enumerate(ang) for o, h in prof])
    k = len(prof)
    F = [(i * k + j, ((i + 1) % m) * k + j, ((i + 1) % m) * k + j + 1, i * k + j + 1) for i in range(m) for j in range(k - 1)]
    run_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.array(prof), axis=0), axis=1))]
    run_ /= run_[-1]
    U = [np.array([[.90 + .09 * run_[j_], i_ / m * 2] for i_, j_ in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]) for i in range(m) for j in range(k - 1)]
    officer = "kind" not in p.who["uniform"].get("cut", {})      # belt, buckle, emblem and rank belong to the uniform
    ob = mesh("Belt", V, F, U, [leather])
    wt = td["weights"]                           # the strap goes where the cloth under it goes, evenly across its width
    at_ = [np.argsort(np.linalg.norm(TV - [c[0] + rad[i] * math.cos(g), c[1] + rad[i] * math.sin(g), zw], axis=1))[:10] for i, g in enumerate(ang)]
    around = np.array([wt[n].mean(0) for n in at_])
    for _ in range(4):
        around = (np.roll(around, 1, 0) + around * 2 + np.roll(around, -1, 0)) / 4
    bind(ob, rig, np.repeat(around, len(prof), 0), bones)
    made.append(ob)
    tree = BVHTree.FromPolygons([tuple(v) for v in fine], [tuple(int(i) for i in f if i >= 0) for f in td["fine"]])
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
            W[:] = fixed
        else:                                    # stiff: each piece moves with the cloth at its middle
            at = 0
            for vs, _ in shapes:
                W[at:at + len(vs)] = fw[[i for _, i, _ in kt.find_n(vs.mean(0), 6)]].mean(0)
                at += len(vs)
        bind(ob, rig, W, bones)
        made.append(ob)
    def flat_on(o, n, across, up):
        """A stiff badge: it lies on the highest points of the cloth under it, never in the folds."""
        n = n / np.linalg.norm(n)
        hits = []
        for a in np.linspace(-1, 1, 15):
            for b in np.linspace(-1, 1, 9):
                h = tree.ray_cast(Vector(o + across * a + up * b + n * .12), Vector(-n))
                if h[0] is not None:
                    hits.append((*(a, b), (np.array(h[0]) - o) @ n))
        H = np.array(hits)
        A_ = np.c_[H[:, :2], np.ones(len(H))]
        tilt = np.linalg.lstsq(A_, H[:, 2], rcond=None)[0]
        rise = (H[:, 2] - A_ @ tilt).max() + .0006
        la, lu = np.linalg.norm(across), np.linalg.norm(up)
        return lambda q, lift: o + across * q[0] / la + up * q[1] / lu + n * (tilt[0] * q[0] / la + tilt[1] * q[1] / lu + tilt[2] + rise + lift)
    rrect = lambda w, h, r: [(sx * (w / 2 - r) + r * math.cos(t), sy * (h / 2 - r) + r * math.sin(t)) for sx, sy, t0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)) for t in np.radians(np.linspace(t0, t0 + 90, 6))]
    arch = lambda r0, r1: [(r1 * math.cos(t), r1 * math.sin(t)) for t in np.linspace(0, np.pi, 25)] + [(r0 * math.cos(t), r0 * math.sin(t)) for t in np.linspace(np.pi, 0, 25)]
    ez = float(J["upper_arm_L"][2]) - .085
    on = flat_on(np.array([.118, -.1, ez]), np.array([.22, -1, .12]), np.array([.026, 0, 0]), np.array([0, 0, .016]))
    badge("Emblem", [bevelled("a", arch(.0118, .0158), .0034, on, metal), bevelled("b", [(x, z - .0062) for x, z in rrect(.052, .0040, .0019)], .0034, on, metal)])
    yb = c[1] - (rad[int(m * .75)] + .0034)
    plate = lambda q, lift: np.array([c[0] + q[0], yb - lift + (q[0] / .05) ** 2 * .002, zw + q[1]])
    badge("Buckle", [bevelled("p", rrect(.058, .048, .007), .0042, plate, metal, .0012),
                     bevelled("a", [(x, z - .002) for x, z in arch(.0085, .0115)], .0058, plate, metal, .0006), bevelled("b", [(x, z - .0075) for x, z in rrect(.036, .003, .0014)], .0058, plate, metal, .0006)], fixed=around[int(m * .75)])
    for n in range(1, 5):                        # rank: bars across the outside of both cuffs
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
            mid = w - ax * (.010 + .0115 * n)

            lay = flat_on(mid, out_, th * .015, ax * .0040)
            shapes.append(bevelled("r", rrect(.030, .0052, .0024), .0018, lay, metal, .0007))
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
            for n in SHAPES:
                D[n].append(finer(shapes[n]["body"][part.of], part.faces) - v)
        elif kind == "hair":
            v, f, u = smooth_skin[part.used] + offs * (1 + .0006 / np.maximum(np.linalg.norm(offs, axis=1, keepdims=True), 1e-5)), part.faces, uv
            w = np.tile(hw, (len(v), 1))
            for n in SHAPES:
                D[n].append((shapes[n]["body"] - rest["body"])[part.of])
        elif kind == "strips":
            v, f, u = part.points, part.faces, uv
            w = np.tile(hw, (len(v), 1))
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
        d[np.linalg.norm(d, axis=1) < 2e-5] = 0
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
    v, f, u, w = finer(rest["body"][h.of], h.faces, [move_uv("hands", x) for x in h.uv], p.weights[h.of]) if p.who.get("fine_hands", True) else (rest["body"][h.of], h.faces, [move_uv("hands", x) for x in h.uv], p.weights[h.of])
    hands = mesh("Hands", v, f, u, [p.mats[0]])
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
