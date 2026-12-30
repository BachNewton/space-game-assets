"""Swaps the old head of a finished character .glb for the new one with a moving mouth.

    python run_blender.py new_head.py <in.glb> <out.glb> <species> [tone=brown] [skin=Skin] [drop=Hair,Eyes] [keep=Collar] [scale=1.0] [y=0.0] [raise=0.0] [sink=.05] [head=tweaks.json]

head= names a small JSON file that changes the species' face for one person, such as {"width": .082, "hair": {"bun": .03}, "brows": {"thick": 1.5}}.

Removes faces that follow the head bone, and all faces of the skin material above the collar; other clothing stays. drop= names
materials to remove entirely (old hair, eyes, brows); keep= names materials never to touch. The new head gets the old one's
height times scale. The skin material left on the hands takes the tone's color. Run movement.py on the result afterwards.
Also writes <out>.tones.json and a <out>_tones/ folder: every skin tone of the species as a color picture for the face and
the matching colors for hands and hair, so the game can vary people by swapping one picture.
"""
import bpy, bmesh, sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from head_model import build, old_head, attach, palette, colors
from face_species import SPECIES, TONES, dressed

a = sys.argv[sys.argv.index("--") + 1:]
src, out, name = a[:3]
opt = dict(x.split("=", 1) for x in a[3:])
drop, keep = [set(filter(None, opt.get(k, "").split(","))) for k in ("drop", "keep")]
skin = set(opt.get("skin", "Skin").split(","))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.render.fps = 30
bpy.ops.import_scene.gltf(filepath=src, bone_heuristic="BLENDER")
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
rig.data.pose_position = "REST"
if rig.animation_data:                                                  # the twelve shared clips come back fresh from movement.py
    rig.animation_data.action = None
    for t in list(rig.animation_data.nla_tracks):
        if t.name in "Idle Walk Run Turn_L Turn_R Sit Stand_Up Console Talk Aim Hit Fall Mouth_Talk Blink".split():
            rig.animation_data.nla_tracks.remove(t)
bpy.context.view_layer.update()
bodies = [o for o in bpy.data.objects if o.type == "MESH" and o.vertex_groups]
pts, cut = [], []
for o in bodies:
    H, N = old_head(o)
    mats = [m.name.split(".")[0] if m else "" for m in o.data.materials]
    co = np.array([o.matrix_world @ v.co for v in o.data.vertices])
    gone = []
    for p in o.data.polygons:
        n = mats[p.material_index]
        if n in keep:
            continue
        vs = list(p.vertices)
        if n in drop or H[vs].all() or (n in skin and N[vs].any()):
            gone.append(p.index)
            if H[vs].all():
                pts += co[vs].tolist()
    cut.append((o, gone))
if not pts:
    sys.exit("PROBLEM found no old head: check bone names and materials " + str([m.name for m in bpy.data.materials]))
pts = np.array(pts)
face = pts[pts[:, 1] < np.percentile(pts[:, 1], 30)]
top, chin = pts[:, 2].max(), face[:, 2].min()
if "chin" in opt: chin = float(opt["chin"])
if "top" in opt: top = float(opt["top"])
top = chin + (top - chin) * float(opt.get("scale", 1))
up = float(opt.get("raise", 0))
for o, gone in cut:
    if gone:
        bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in gone], context="FACES")
        bm.to_mesh(o.data); bm.free()
        if not o.data.polygons:
            bpy.data.objects.remove(o)
spec = dressed(name, opt.get("tone"))
if "head" in opt:
    spec["head"] = dict(spec["head"])
    for k, v in json.load(open(opt["head"], encoding="utf-8")).items():
        spec["head"][k] = spec["head"].get(k, {}) | v if isinstance(v, dict) and isinstance(spec["head"].get(k, {}), dict) else v
size = (top - chin) / (2 * spec["head"].get("height", .112))
new = build(name, spec, floor=-(chin + spec["head"].get("height", .112) * size - (rig.matrix_world @ rig.data.bones["neck"].head_local).z + float(opt.get("sink", .05))) / size)
y = pts[:, 1].min() * .5 + pts[:, 1].max() * .5
k = attach(new, rig, top + up, chin + up, y=float(opt["y"]) if "y" in opt else y)
for m in bpy.data.materials:
    if m.name.split(".")[0] in skin and m.use_nodes:
        b = m.node_tree.nodes.get("Principled BSDF")
        if b and not b.inputs["Base Color"].is_linked:
            b.inputs["Base Color"].default_value = (*spec["skin"], 1)
rig.data.pose_position = "POSE"
bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_animation_mode="NLA_TRACKS", export_morph=True, export_apply=False, export_skins=True, export_extras=True, export_optimize_animation_size=False)
folder, info = os.path.splitext(out)[0] + "_tones", {}
os.makedirs(folder, exist_ok=True)
for t in TONES[name]:
    s = dressed(name, t)
    m, _ = palette("t", colors(s), False)
    im = next(n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image.colorspace_settings.name == "sRGB")
    im.filepath_raw, im.file_format = os.path.join(folder, t + ".png"), "PNG"
    im.save()
    info[t] = dict(face_picture=os.path.basename(folder) + f"/{t}.png", skin_linear=[round(c, 4) for c in s["skin"]], hair_linear=[round(c, 4) for c in s["hair"]])
json.dump(info, open(os.path.splitext(out)[0] + ".tones.json", "w"), indent=1)
tri = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
print(f"NEWHEAD {name} old head {chin:.3f} to {top:.3f} m, new scale {k:.2f}, {tri} triangles, removed {sum(len(g) for _, g in cut)} faces, materials {sorted({m.name for o in bpy.data.objects if o.type=='MESH' for m in o.data.materials if m})}")
