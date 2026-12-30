"""Builds a species' people kit: one .glb with every part on one skeleton, and kit.json, which says how parts combine.

    python run_blender.py people_kit.py <set folder>/people-kit/spec.json

The spec (paths are relative to it):
  species, name       face_species name; file name of the kit (<name>_kit.glb)
  base                character .glb whose skeleton, clips and head size everything takes
  skin                names of skin materials, in any file (they become one material, Skin)
  outfits             {name: {file, drop: [materials], split: {part: [materials]}, roles, dyes, rank_choices, not_hair: [styles]}}
                      split makes a hat or bag of those materials, to be listed under gear with the same name
  faces               {name: {age, weight, hair: [styles it may wear], build, height, head: {changes to the species' face}}}
  hair                {style: {weight, no_hat, hair: {...} or null for none}}
  hair_colors         {name: linear color}; tone_hair: {tone: [names]} limits them; old_hair_colors: [names]
  face_extras         {name: {chance, slot, faces, signs: [...]}} beards, paint, jewelry: signs as in face_species
  gear                {name: {file, bone, slot, not_with, hides_hair, hair_under}}; file is left out for parts made by split;
                      hair_under is the haircut worn beneath a hat
  groups              {crew: {outfits: {name: weight}, gear: {name: chance}, hair: [...]}, away_team: ..., civilians: ...}
  build, height       {Slim: [mean, spread], ...}; [shortest, tallest] as a scale of the whole person

Nodes: Body_<outfit>, Rank_<outfit>_<n>, Face_<face>, Hair_<style>_<face>, Extra_<extra>_<face>, Gear_<gear>.
Bodies, ranks and gear share the morph targets Slim, Broad, Curvy and Belly: set them alike on all of one person's parts.
"""
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit_sockets  # noqa: E402
import people_roll  # noqa: E402
from face_species import TONES, dressed  # noqa: E402
from head_model import build, colors, ease, palette  # noqa: E402

SPEC = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
HERE = os.path.dirname(SPEC)
S = json.load(open(SPEC, encoding="utf-8"))
SP = S["species"]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.render.fps = 30
PROBLEMS = []


def bring(path):
    before, acts = set(bpy.data.objects), set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, path), bone_heuristic="BLENDER")
    new = [o for o in bpy.data.objects if o not in before]
    for o in [o for o in new if o.name.startswith(("Icosphere", "Collision", "Trigger"))]:
        new.remove(o)
        bpy.data.objects.remove(o)
    return next((o for o in new if o.type == "ARMATURE"), None), [o for o in new if o.type == "MESH"], [a for a in bpy.data.actions if a not in acts]


def is_head(o):
    return bool(o.data.shape_keys and "blink" in o.data.shape_keys.key_blocks)


rig, meshes, _ = bring(S["base"])
rig.name = "Skeleton"
rig.data.pose_position = "REST"
bpy.context.view_layer.update()
bone = {b.name: (rig.matrix_world @ b.head_local, rig.matrix_world @ b.tail_local) for b in rig.data.bones}

# ---- how large the base character's head is and where it sits: read back from the way head_model weights the neck
old = next(o for o in meshes if is_head(o))
half = old.get("half_height") or old.data.get("half_height") or dressed(SP)["head"].get("height", .112)
co = np.array([old.matrix_world @ v.co for v in old.data.vertices])
g_head = old.vertex_groups["head"].index
w = np.array([sum(g.weight for g in v.groups if g.group == g_head) for v in old.data.vertices])
t = np.linspace(0, 1, 2001)
between = (w > .02) & (w < .98)
z = -1.12 + .32 * np.interp(w[between], t * t * (3 - 2 * t), t)
slope, MID = np.polyfit(z, co[between][:, 2], 1)
K = slope / half
old_neck = co[between][:, :2]
OLD = BVHTree.FromPolygons([Vector(c) for c in co], [tuple(p.vertices) for p in old.data.polygons])
if "head_scale" in S:
    K = S["head_scale"]
print(f"HEAD half height {half:.3f}, scale {K:.3f}, middle at {MID:.3f} m", flush=True)

# ---- bodies
HIP, NECK, AXIS = bone["thigh_L"][0].z, bone["neck"][0].z, bone["hips"][0].y
SHAPES = dict(  # how high between hip joint (0) and neck (1): width, depth, extra depth in front
    Slim=([-.5, -.2, 0, .29, .57, .82, 1], [1, .94, .92, .90, .93, 1, 1], [1, .94, .91, .88, .92, 1, 1], [1] * 7, .92),
    Broad=([-.5, -.2, 0, .29, .57, .82, 1], [1, 1.05, 1.07, 1.10, 1.10, 1.02, 1], [1, 1.05, 1.07, 1.11, 1.10, 1.02, 1], [1] * 7, 1.10),
    Curvy=([-.5, -.2, 0, .29, .44, .60, .82, 1], [1, 1.05, 1.08, .92, .96, 1.0, 1, 1], [1, 1.05, 1.09, .94, .98, 1.0, 1, 1], [1, 1, 1, 1, 1.06, 1.12, 1, 1], .96),
    Belly=([-.4, -.12, .06, .24, .42, .62, .82], [1, 1.04, 1.09, 1.11, 1.08, 1.02, 1], [1, 1.02, 1.05, 1.06, 1.05, 1.02, 1], [1, 1.08, 1.20, 1.27, 1.18, 1.04, 1], 1.05))
ARMS = [f"{b}_{s}" for b in ("shoulder", "upper_arm", "forearm", "hand", "fingers", "thumb") for s in "LR"]


def weights(o, names):
    ids = {g.index for g in o.vertex_groups if g.name in names}
    return np.array([sum(g.weight for g in v.groups if g.group in ids) for v in o.data.vertices])


def shape(o):
    """Gives a mesh the four build morphs. Everything a person wears uses the same formula, so nothing pokes through."""
    p = np.array([v.co for v in o.data.vertices])
    u, arm = (p[:, 2] - HIP) / (NECK - HIP), weights(o, ARMS)
    trunk = np.clip(1 - 2 * arm, 0, 1)
    if o.data.shape_keys is None:
        o.shape_key_add(name="Basis")
    for name, (at, wide, deep, front, sleeve) in SHAPES.items():
        q = p.copy()
        q[:, 0] *= 1 + (np.interp(u, at, wide) - 1) * trunk
        f = np.interp(u, at, deep) * (1 + (np.interp(u, at, front) - 1) * ease(-(p[:, 1] - AXIS), 0, .08))
        q[:, 1] = AXIS + (p[:, 1] - AXIS) * (1 + (f - 1) * trunk)
        for side in "LR":                                                        # sleeves grow around the arm's own line
            for b in ("upper_arm", "forearm"):
                k = weights(o, [f"{b}_{side}"])
                if k.max() > 0:
                    a, e = [np.array(x) for x in bone[f"{b}_{side}"]]
                    d = (e - a) / np.linalg.norm(e - a)
                    off = (p - a) - ((p - a) @ d)[:, None] * d
                    q += off * ((sleeve - 1) * k)[:, None]
        key = o.shape_key_add(name=name, from_mix=False)
        key.data.foreach_set("co", q.astype(np.float32).ravel())
        key.value = 0


skin = bpy.data.materials.new("Skin")
skin.use_nodes = True
first = next(iter(TONES[SP]))
skin.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*TONES[SP][first][0], 1)
skin.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .6
is_skin = lambda m: m and (m.name.split(".")[0] in S.get("skin", ["Skin"]) or m.name == "Skin")
SHARED = {}


def adopt(o, from_rig):
    """Moves a mesh onto the kit's skeleton. A smaller or larger character is first brought to the kit's size."""
    k = 1.0
    if from_rig:
        k = NECK / (from_rig.matrix_world @ from_rig.data.bones["neck"].head_local).z
    m = o.matrix_world.copy()
    o.parent = None
    for x in list(o.modifiers):
        o.modifiers.remove(x)
    o.data = o.data.copy()
    o.data.transform(m)
    o.data.transform(m.Scale(k, 4))
    o.matrix_world.identity()
    o.animation_data_clear()
    o.parent = rig
    o.matrix_parent_inverse = rig.matrix_world.inverted()
    o.modifiers.new("Armature", "ARMATURE").object = rig
    for i, x in enumerate(o.data.materials):
        if is_skin(x):
            o.data.materials[i] = skin
    if from_rig:
        off = {b.name: ((from_rig.matrix_world @ b.head_local) * k - bone[b.name][0]).length for b in from_rig.data.bones if b.name in bone}
        far = max(off, key=off.get)
        if off[far] > .015:
            PROBLEMS.append(f"{o.name}: its {far} sits {off[far] * 100:.1f} cm from the kit skeleton's")
        lost = [g.name for g in o.vertex_groups if g.name not in bone and weights(o, [g.name]).max() > .01]
        if lost:
            PROBLEMS.append(f"{o.name}: bones the kit skeleton lacks: {lost}")
    return k


def carve(o, names):
    """Splits off the faces that use certain materials."""
    ids = {i for i, m in enumerate(o.data.materials) if m and m.name.split(".")[0] in names}
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    for x in (*o.data.vertices, *o.data.edges):
        x.select = False
    for p in o.data.polygons:
        p.select = p.material_index in ids
    if not any(p.select for p in o.data.polygons):
        return None
    before = set(bpy.data.objects)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.separate(type="SELECTED")
    bpy.ops.object.mode_set(mode="OBJECT")
    return next(x for x in bpy.data.objects if x not in before)


def tidy(o):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.material_slot_remove_unused()


out = dict(outfits={}, gear={})
for name, f in S["outfits"].items():
    r2, ms, acts = bring(f["file"])
    r2.data.pose_position = "REST"
    bpy.context.view_layer.update()
    ranks, body = [], []
    for o in ms:
        if is_head(o) or o.name.split(".")[0] in f.get("drop_nodes", []):
            bpy.data.objects.remove(o)
            continue
        adopt(o, r2)
        (ranks if o.name.startswith("RankBar") else body).append(o)
    bpy.data.objects.remove(r2)
    for a in acts:
        bpy.data.actions.remove(a)
    bpy.ops.object.select_all(action="DESELECT")
    for o in body:
        o.select_set(True)
    bpy.context.view_layer.objects.active = max(body, key=lambda o: len(o.data.polygons))
    if len(body) > 1:
        bpy.ops.object.join()
    b = bpy.context.view_layer.objects.active
    if f.get("drop"):
        x = carve(b, f["drop"])
        if x:
            bpy.data.objects.remove(x)
    for part, names in f.get("split", {}).items():
        x = carve(b, names)
        if x is None:
            sys.exit(f"PROBLEM {name}: no faces use {names}; it has {[m.name for m in b.data.materials]}")
        x.name = x.data.name = "Gear_" + part
        tidy(x)
        shape(x)
        out["gear"][part] = x
    b.name = b.data.name = "Body_" + name
    tidy(b)
    shape(b)
    for i, o in enumerate(sorted(ranks, key=lambda o: o.name)):
        o.name = o.data.name = f"Rank_{name}_{i + 1}"
        shape(o)
    out["outfits"][name] = dict(node=b.name, ranks=len(ranks), materials=[m.name for m in b.data.materials])
for o in meshes:
    bpy.data.objects.remove(o)
for name, g in S.get("gear", {}).items():
    if "file" in g:
        r2, ms, acts = bring(g["file"])
        for o in ms:
            adopt(o, r2)
            if g.get("bone"):
                o.vertex_groups.clear()
                o.vertex_groups.new(name=g["bone"]).add(range(len(o.data.vertices)), 1.0, "REPLACE")
        bpy.ops.object.select_all(action="DESELECT")
        for o in ms:
            o.select_set(True)
        bpy.context.view_layer.objects.active = ms[0]
        if len(ms) > 1:
            bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active
        o.name = o.data.name = "Gear_" + name
        shape(o)
        out["gear"][name] = o
        if r2:
            bpy.data.objects.remove(r2)
        for a in acts:
            bpy.data.actions.remove(a)
    elif name not in out["gear"]:
        sys.exit(f"PROBLEM gear {name} has no file and no outfit splits it off")

# ---- heads
base = dressed(SP)
FIXED = {k: v for k, v in (base["head"] | S.get("head", {})).items() if k.startswith("neck")}     # one neck, so every head fits every collar
mat = palette(SP, colors(base), False)
sink = S.get("sink", .05)


def merged(changes, **more):
    s = dict(base, head=dict(base["head"]))
    for part in (S.get("head", {}), changes, FIXED, more):
        for k, v in part.items():
            was = s["head"].get(k)
            s["head"][k] = was | v if isinstance(v, dict) and isinstance(was, dict) else v
    return s


def head_part(name, s, only, clips, loose=False):
    h = s["head"].get("height", .112)
    floor = -((MID - NECK) + sink) / K
    o = build(SP, s, floor=floor, clips=clips, only=only, mat=mat, loose=loose)
    o.data.transform(o.matrix_world.Scale(K, 4), shape_keys=True)
    chin_up = (h - half) * K                                                      # chins line up, taller faces grow upward
    o.data.transform(o.matrix_world.Translation((bone["head"][0].x, YAT, MID + chin_up)), shape_keys=True)
    o.name = o.data.name = name
    print("PART", name, flush=True)
    o.parent = rig
    o.matrix_parent_inverse = rig.matrix_world.inverted()
    o.modifiers.new("Armature", "ARMATURE").object = rig
    if not clips:                                                                 # drop the mouth shapes that don't move this part
        rest = np.array([v.co for v in o.data.vertices])
        for k in list(o.data.shape_keys.key_blocks)[1:]:
            c = np.empty(rest.size, np.float32)
            k.data.foreach_get("co", c)
            if np.abs(c.reshape(-1, 3) - rest).max() < .0002:
                o.shape_key_remove(k)
        if len(o.data.shape_keys.key_blocks) == 1:
            o.shape_key_clear()
    return o


YAT = 0.0                                                                         # first guess, then line the necks up
probe = head_part("probe", merged({}), lambda k: k == "skin", False)
pw = weights(probe, ["head"])
pn = np.array([v.co for v in probe.data.vertices])[(pw > .02) & (pw < .98)]
YAT = S.get("head_y", float((old_neck[:, 1].min() + old_neck[:, 1].max()) / 2 - (pn[:, 1].min() + pn[:, 1].max()) / 2))
bpy.data.objects.remove(probe)

middle = Vector((bone["head"][0].x, YAT, MID))
hair_ok = {}
NOT_FACE = lambda k: k == "hair" or k == "sign_hair" and not S.get("sign_hair_on_face", True)
for fname, f in S["faces"].items():
    plain = merged(f.get("head", {}))
    head_part("Face_" + fname, plain, lambda k: not NOT_FACE(k), True)
    for style, h in S["hair"].items():
        if h.get("hair") is None or (f.get("hair") and style not in f["hair"]):
            continue
        s = merged(f.get("head", {}))
        s["head"]["hair"] = h["hair"]
        o = head_part(f"Hair_{style}_{fname}", s, lambda k: k == "hair", False, True)
        over = 0
        for v in o.data.vertices:                                                 # does it stay inside the crew's own head and hair, so inside the helmet?
            d = v.co - middle
            hit = OLD.ray_cast(middle + d.normalized() * .5, -d.normalized())
            if hit[0] is not None:
                over = max(over, d.length - (hit[0] - middle).length)
            elif d.length > .02 and v.co.z > MID - half * K:
                over = max(over, d.length)
        hair_ok[style] = max(hair_ok.get(style, 0), over)
    for x, e in S.get("face_extras", {}).items():
        if e.get("faces") and fname not in e["faces"]:
            continue
        s = merged(f.get("head", {}))
        s["head"]["signs"] = e["signs"]
        head_part(f"Extra_{x}_{fname}", s, lambda k: k.startswith("sign_"), False, True)

# ---- colors: one small picture per skin tone and hair color, used by face, hair and extras alike
os.makedirs(os.path.join(HERE, "colors"), exist_ok=True)
tones = {}
for tone, (sk, usual) in TONES[SP].items():
    if tone in S.get("skip_tones", []):
        continue
    table = {}
    for hc in S.get("tone_hair", {}).get(tone) or S["hair_colors"]:
        s = dressed(SP, tone, tuple(S["hair_colors"][hc]))
        m, _ = palette("t", colors(s), False)
        im = next(n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image.colorspace_settings.name == "sRGB")
        im.filepath_raw, im.file_format = os.path.join(HERE, "colors", f"{tone}_{hc}.png"), "PNG"
        im.save()
        table[hc] = f"colors/{tone}_{hc}.png"
    tones[tone] = dict(weight=S.get("tone_weights", {}).get(tone, 1), skin_linear=[round(c, 4) for c in sk], hair_colors={k: 1 for k in table}, pictures=table)
for m in list(bpy.data.materials):
    if not m.users:
        bpy.data.materials.remove(m)

# ---- save
rig.data.pose_position = "POSE"
for o in [o for o in bpy.data.objects if o.type == "EMPTY" and not o.children]:      # holders left behind by the source files
    bpy.data.objects.remove(o)
bpy.ops.object.mode_set(mode="OBJECT") if bpy.context.object and bpy.context.object.mode != "OBJECT" else None
bpy.ops.object.select_all(action="SELECT")
file = os.path.join(HERE, S["name"] + "_kit.glb")
bpy.ops.export_scene.gltf(filepath=file, export_format="GLB", use_selection=True, export_animation_mode="NLA_TRACKS", export_morph=True, export_apply=False, export_skins=True, export_extras=True, export_optimize_animation_size=False)
tri = lambda n: sum(len(p.vertices) - 2 for p in bpy.data.objects[n].data.polygons)
faces = {k: {a: b for a, b in v.items() if a != "head"} | dict(node="Face_" + k, triangles=tri("Face_" + k)) for k, v in S["faces"].items()}
hair = {k: {a: b for a, b in v.items() if a != "hair"} | dict(node=None if v.get("hair") is None else f"Hair_{k}_<face>", under_helmet=v.get("hair") is None or hair_ok[k] < .006) for k, v in S["hair"].items()}
extras = {k: {a: b for a, b in v.items() if a != "signs"} | dict(node=f"Extra_{k}_<face>") for k, v in S.get("face_extras", {}).items()}
outfits = {k: {a: b for a, b in v.items() if a not in ("file", "drop", "split", "drop_nodes")} | out["outfits"][k] | dict(triangles=tri("Body_" + k)) for k, v in S["outfits"].items()}
gear = {k: {a: b for a, b in v.items() if a not in ("file", "bone")} | dict(node="Gear_" + k, triangles=tri("Gear_" + k)) for k, v in S.get("gear", {}).items()}
kit = dict(species=SP, file=os.path.basename(file), build=S["build"], height=S["height"], skin_tones=tones, old_hair_colors=S.get("old_hair_colors", []),
           faces=faces, hair=hair, face_extras=extras, outfits=outfits, gear=gear, dye_colors=S.get("dye_colors", {}), groups=S["groups"])
looks = sum(len(v.get("hair") or S["hair"]) for v in S["faces"].values()) * sum(len(t["pictures"]) for t in tones.values())
kit["different_heads"] = looks
json.dump(kit, open(os.path.join(HERE, "kit.json"), "w", encoding="utf-8"), indent=1)
json.dump({g: people_roll.crew(kit, 24, 7, g) for g in kit["groups"]}, open(os.path.join(HERE, "people.json"), "w", encoding="utf-8"), indent=1)
heaviest = max(v["triangles"] for v in outfits.values()) + max(v["triangles"] for v in faces.values()) + max([tri(o.name) for o in bpy.data.objects if o.name.startswith("Hair_")] or [0])
def extra(table, size):
    slots = {}
    for k, v in table.items():
        slots[v.get("slot", k)] = max(slots.get(v.get("slot", k), 0), size(k))
    return sum(slots.values())


head = heaviest - max(v["triangles"] for v in outfits.values()) + extra(extras, lambda k: max([tri(o.name) for o in bpy.data.objects if o.name.startswith(f"Extra_{k}_")] or [0]))
wears = lambda o: {k: v for g in kit["groups"].values() if o in g["outfits"] for k in g.get("gear", {}) for v in [gear[k]] if o not in v.get("not_with", [])}
most = head + max(v["triangles"] + extra(wears(o), lambda k: gear[k]["triangles"]) for o, v in outfits.items())   # each outfit with only the gear that goes with it
if most > 40000:
    PROBLEMS.append(f"a person with everything on could reach {most} triangles; the limit is 40000")
print("SOCKETS", kit_sockets.add(HERE)[2])
for p in PROBLEMS:
    print("PROBLEM", p)
print(f"KIT OK {S['name']}: {len(faces)} faces, {len(hair)} haircuts, {len(outfits)} outfits, {len(gear)} pieces of gear, {looks} different heads, {os.path.getsize(file) / 1e6:.1f} MB, heaviest person {heaviest} triangles, {most} with everything on")
print("HAIR over the helmet line (mm):", {k: round(v * 1000, 1) for k, v in hair_ok.items()})
