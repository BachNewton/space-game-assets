"""Assembles people from a finished kit file, the way a game would, and takes their picture.

    python run_blender.py people_view.py <people-kit folder> <out.png> [group=crew] [count=24] [seed=7] [close] [clip=Idle] [light=1.0]

A name ending in .mp4 makes a film instead (film=8 seconds): everyone moves, talks and blinks in their own time. walk: the group walks toward
the camera (pace=1.4 meters per second, which must match the Walk clip).

close: heads and shoulders only. Prints a PROBLEM line for hair, hats or beards that cut into clothing or each other.
chat: a loose half circle, turned toward each other. People always stand further apart than they reach, whatever the layout, and a film
prints a PROBLEM line and stops if two of them touch.
"""
import json
import math
import os
import random
import re
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import people_roll  # noqa: E402

a = sys.argv[sys.argv.index("--") + 1:]
KIT, OUT = map(os.path.abspath, a[:2])
opt = dict(x.split("=", 1) for x in a[2:] if "=" in x)
close = "close" in a
FILM, WALK, CHAT = OUT.endswith(".mp4"), "walk" in a, "chat" in a
kit = json.load(open(os.path.join(KIT, "kit.json"), encoding="utf-8"))
people = people_roll.crew(kit, int(opt.get("count", 24)), int(opt.get("seed", 7)), opt.get("group", "crew"))
r = random.Random(3)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 30
bpy.ops.import_scene.gltf(filepath=os.path.join(KIT, kit["file"]))
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
# Blender gives an animated face an empty holder with its name and calls the face itself "Face_x.001"
part = {re.sub(r"\.\d{3}$", "", o.name): o for o in bpy.data.objects if o.type == "MESH"}
for o in part.values():
    o.hide_render = True
    if o.data.shape_keys and o.data.shape_keys.animation_data:
        for t in o.data.shape_keys.animation_data.nla_tracks:
            t.mute = True
tracks = {t.name: t for t in rig.animation_data.nla_tracks}
rig.animation_data.action = None
for t in tracks.values():
    t.mute = True
clips = opt.get("clip", "Idle,Idle,Talk" if not close else "Idle").split(",")
looks = {}


def painted(m, key, image=None, color=None):
    """A material in another color: a picture for heads, a plain color for cloth and hands."""
    k = (m.name, key)
    if k not in looks:
        n = m.copy()
        b = next(x for x in n.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
        if image:
            t = b.inputs["Base Color"].links[0].from_node
            t.image = bpy.data.images.load(os.path.join(KIT, image), check_existing=True)
        else:
            b.inputs["Base Color"].default_value = (*color, 1)
        looks[k] = n
    return looks[k]


def assemble(p, place, turn, clip, frame):
    tone = kit["skin_tones"][p["skin_tone"]]
    names = [kit["outfits"][p["outfit"]]["node"], "Face_" + p["face"]] + [f"Extra_{e}_{p['face']}" for e in p["face_extras"]] + ["Gear_" + g for g in p["gear"]]
    names += [f"Rank_{p['outfit']}_{i + 1}" for i in range(p["rank"])]
    if p["hair"] and kit["hair"][p["hair"]]["node"]:
        names.append(f"Hair_{p['hair']}_{p['face']}")
    for t in tracks.values():
        t.mute = t.name != clip
    sc.frame_set(frame)
    talk = clip == "Talk"
    for n in names:
        k = part[n].data.shape_keys
        for b in (k.key_blocks if k else []):
            b.value = p["shape"].get(b.name, 0) if b.name in ("Slim", "Broad", "Curvy", "Belly") else {"smile": .35, "viseme_aa": .6 if talk else 0}.get(b.name, 0)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    move = Matrix.Translation(place) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Scale(p["height"], 4)
    trees = {}
    for n in names:
        e = part[n].evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(e, preserve_all_data_layers=True, depsgraph=dg)
        me.transform(part[n].matrix_world)
        trees[n] = (BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(q.vertices) for q in me.polygons]), me)
        for i, m in enumerate(me.materials):
            if m is None:
                continue
            base = m.name.split(".")[0]
            if base == "Skin":
                me.materials[i] = painted(m, p["skin_tone"], color=tone["skin_linear"])
            elif base in p["dyes"]:
                me.materials[i] = painted(m, p["dyes"][base], color=kit["dye_colors"][p["dyes"][base]])
            elif n.startswith(("Face_", "Hair_", "Extra_")):
                me.materials[i] = painted(m, p["skin_tone"] + p["hair_color"], image=tone["pictures"][p["hair_color"]])
        me.transform(move)
        o = bpy.data.objects.new("P", me)
        sc.collection.objects.link(o)
    return names


def live(p, place, turn, clip, offset):
    """The same person as a moving copy: own skeleton, own face, own timing."""
    tone = kit["skin_tones"][p["skin_tone"]]
    names = [kit["outfits"][p["outfit"]]["node"], "Face_" + p["face"]] + [f"Extra_{e}_{p['face']}" for e in p["face_extras"]] + ["Gear_" + g for g in p["gear"]]
    names += [f"Rank_{p['outfit']}_{i + 1}" for i in range(p["rank"])]
    if p["hair"] and kit["hair"][p["hair"]]["node"]:
        names.append(f"Hair_{p['hair']}_{p['face']}")

    def run(track, stretch=1.0, start=0, once=False):
        track.mute = False
        st = track.strips[0]
        st.scale = stretch
        long = (st.action_frame_end - st.action_frame_start) * stretch
        st.repeat = 1 if once else math.ceil((LAST + start) / long) + 1
        st.frame_start = 1 - start

    mine = rig.copy()
    sc.collection.objects.link(mine)
    for t in mine.animation_data.nla_tracks:
        t.mute = t.name != clip
        if t.name == clip:
            run(t, p["height"] if clip == "Walk" else 1, offset)
    mine.matrix_world = Matrix.Translation(place) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Scale(p["height"], 4) @ rig.matrix_world
    face = None
    for n in names:
        o = part[n].copy()
        o.data = part[n].data.copy()
        sc.collection.objects.link(o)
        o.hide_render = False
        o.parent = mine
        for m in o.modifiers:
            if m.type == "ARMATURE":
                m.object = mine
        k = o.data.shape_keys
        for b in (k.key_blocks if k else []):
            b.value = p["shape"].get(b.name, 0) if b.name in ("Slim", "Broad", "Curvy", "Belly") else {"smile": .35}.get(b.name, 0)
        if n.startswith("Face_"):
            face = k
            for t in (k.animation_data.nla_tracks if k and k.animation_data else []):
                name = t.name.split(".")[0]
                t.mute = True
                if name == "Mouth_Talk" and clip == "Talk":
                    run(t, 1, offset)
                elif name == "Blink":                     # NLA repeats would blink without a pause, so each blink is its own strip
                    run(t, 1, -r.randint(5, 60), True)
                    act, at = t.strips[0].action, t.strips[0].frame_end
                    while at < LAST:
                        at += r.randint(50, 130)
                        x = t.strips.new("Blink", int(at), act)
                        at = x.frame_end
                    for x in t.strips:
                        x.extrapolation, x.blend_type = "NOTHING", "COMBINE"
        elif k and face and n.startswith(("Hair_", "Extra_")):
            if k.animation_data:
                k.animation_data_clear()
            for b in k.key_blocks[1:]:
                if b.name in face.key_blocks:
                    d = b.driver_add("value").driver
                    d.type = "AVERAGE"
                    v = d.variables.new()
                    v.targets[0].id_type, v.targets[0].id, v.targets[0].data_path = "KEY", face, f'key_blocks["{b.name}"].value'
        for i, m in enumerate(o.data.materials):
            if m is None:
                continue
            base = m.name.split(".")[0]
            if base == "Skin":
                o.data.materials[i] = painted(m, p["skin_tone"], color=tone["skin_linear"])
            elif base in p["dyes"]:
                o.data.materials[i] = painted(m, p["dyes"][base], color=kit["dye_colors"][p["dyes"][base]])
            elif n.startswith(("Face_", "Hair_", "Extra_")):
                o.data.materials[i] = painted(m, p["skin_tone"] + p["hair_color"], image=tone["pictures"][p["hair_color"]])
    movers.append(mine)
    return names


def tangled():
    """Every haircut and extra against every outfit's collar and every piece of gear, at rest: share of its points inside cloth."""
    for t in tracks.values():
        t.mute = t.name != "Idle"
    sc.frame_set(1)
    dg = bpy.context.evaluated_depsgraph_get()
    tree = {}
    for n, o in part.items():
        if n.startswith(("Body_", "Gear_")):
            tree[n] = BVHTree.FromObject(o, dg)
    found = {}
    for n, o in part.items():
        if not n.startswith(("Hair_", "Face_")):
            continue
        e = o.evaluated_get(dg)
        v = np.array([o.matrix_world @ x.co for x in e.data.vertices])
        faces = BVHTree.FromObject(o, dg)
        for m, t in tree.items():
            if m.startswith("Gear_") and (kit["gear"][m[5:]].get("hides_hair") and n.startswith("Hair_") and n[5:].rsplit("_", 1)[0] != kit["gear"][m[5:]].get("hair_under")):
                continue
            if n.startswith("Hair_") and m.startswith("Body_") and n[5:].rsplit("_", 1)[0] in kit["outfits"][m[5:]].get("not_hair", []):
                continue
            hits = len({i for i, _ in faces.overlap(t)})
            if hits:
                found.setdefault((n.split("_")[0] + "_" + (n[5:].rsplit("_", 1)[0] if n.startswith("Hair_") else "neck"), m), []).append(hits)
    for (n, m), h in sorted(found.items()):
        if n != "Face_neck" or m.startswith("Gear_"):
            print(f"TOUCHES {n} with {m}: {len(h)} faces, up to {max(h)} polygons")


if "check" in a:
    tangled()


def reach():
    """How far the widest of these people reaches to a side, to the front and to the back in the clips they play."""
    far = np.zeros(3)
    for clip in {"Walk"} if WALK else {c for c in clips if c in tracks} or {"Idle"}:
        for t in tracks.values():
            t.mute = t.name != clip
        long = int(tracks[clip].strips[0].frame_end)
        for f in range(1, long + 1, max(1, long // 8)):
            sc.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get()
            for p in people:
                o = part[kit["outfits"][p["outfit"]]["node"]].evaluated_get(dg)
                v = np.empty(len(o.data.vertices) * 3)
                o.data.vertices.foreach_get("co", v)
                v = (v.reshape(-1, 3) @ np.array(o.matrix_world)[:3, :3].T + np.array(o.matrix_world)[:3, 3]) * p["height"]
                far = np.maximum(far, [np.abs(v[:, 0]).max(), -v[:, 1].min(), v[:, 1].max()])
    return far


def touching():
    """Pairs of people whose bodies meet at any time in the film."""
    bad = {}
    for f in range(1, LAST + 1, 10):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        trees = []
        for m in movers:
            for o in m.children:
                if o.name.startswith("Body_"):
                    e = o.evaluated_get(dg)
                    trees.append((m, BVHTree.FromPolygons([o.matrix_world @ v.co for v in e.data.vertices], [q.vertices[:] for q in e.data.polygons])))
        for i, (m, t) in enumerate(trees):
            for k, u in trees[i + 1:]:
                if t.overlap(u):
                    bad.setdefault((movers.index(m) + 1, movers.index(k) + 1), []).append(f)
    return bad
LAST = int(float(opt.get("film", 8)) * 30)
movers = []
n = len(people)
rows = int(opt.get("rows", 1 if n <= 7 else 2 if n <= 14 else 3))
per = math.ceil(n / rows)
tall = max(v.co.z for v in part[next(iter(kit["outfits"].values()))["node"]].data.vertices) + .3
side, front, back = reach()
APART = float(opt.get("apart", .8))        # chat: how near they stand, as a share of the usual gap
gap = max((.72 if not close else .42) * tall / 1.75, side * 2.12)
deep = max((1.05 if not close else .7) * tall / 1.75, (front + back) * 1.06)
arc = math.radians(100) / max(1, n - 1)
used = []
for i, p in enumerate(people):
    row, col = divmod(i, per)
    x = (col - (per - 1) / 2 + (.5 if row % 2 else 0) - (.25 if rows > 1 else 0)) * gap
    y = row * deep
    turn = r.uniform(-.25, .25) * (0 if WALK else 1) - x * (0 if WALK else .06)
    clip = r.choice([c for c in clips if c in tracks] or ["Idle"])
    if row < rows - 1 and clip == "Console":
        clip = "Idle"
    # rows step up like a group photo
    if WALK:                                             # a loose wedge, each with their own step
        clip, x, y = "Walk", x * 1.25, abs(x) * .55 + r.uniform(-.2, .2)
    if CHAT:
        at, round_ = (i - (n - 1) / 2) * arc, gap * APART / (2 * math.sin(arc / 2))
        x, y, turn = round_ * math.sin(at), round_ * (math.cos(at) - 1), -.75 * at
        clip = "Talk" if i % 2 == 0 else "Idle"
    used += (live if FILM else assemble)(p, Vector((x, y, row * .34 * tall / 1.75)), turn, clip, r.randint(1, 50))
    if row:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, row * .17 * tall / 1.75))
        s = bpy.context.object
        s.scale = (gap * 1.001, deep, row * .34 * tall / 1.75)
        m = bpy.data.materials.get("Step") or bpy.data.materials.new("Step")
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.11, .115, .125, 1)
        s.data.materials.append(m)
g = bpy.data.materials.new("Ground")
g.use_nodes = True
g.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.13, .135, .145, 1)
g.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .7
bpy.ops.mesh.primitive_plane_add(size=80)
bpy.context.object.data.materials.append(g)
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (.20, .215, .24, 1)
L = float(opt.get("light", 1))
w.node_tree.nodes["Background"].inputs[1].default_value = .9 * L
for at, power, size in (((-4, -7, 6), 620, 4), ((6, -5, 4), 240, 5), ((0, 9, 7), 500, 5)):
    l = bpy.data.lights.new("l", "AREA")
    l.energy, l.size = power * L * (per * gap / 5) ** 1.2 + 60 * L, size
    o = bpy.data.objects.new("l", l)
    sc.collection.objects.link(o)
    o.location = Vector(at) * max(1, per * gap / 6)
    o.rotation_euler = (Vector((0, 1, tall * .6)) - o.location).to_track_quat("-Z", "Y").to_euler()
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.lens = 70
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
wide = (per + .7) * gap if not CHAT else 2 * gap * APART / (2 * math.sin(arc / 2)) * math.sin(math.radians(50)) + gap * .5
high = (tall * .45 if close else tall * 1.06) + (rows - 1) * (.34 + .12) * tall / 1.75
mid = Vector((0, (rows - 1) * deep / 2 - (gap * .6 if CHAT else 0), (tall * .86 if close else tall * .5) + (rows - 1) * .17 * tall / 1.75))
far = max(wide / (36 / 70), high / (36 / 70 * 9 / 16)) * 1.04
cam.location = mid + Vector((0, -far - (rows - 1) * .3, far * .09))
cam.rotation_euler = (mid - cam.location).to_track_quat("-Z", "Y").to_euler()
sc.render.engine = "BLENDER_EEVEE_NEXT"
sc.eevee.taa_render_samples = 48
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.render.filepath = os.path.abspath(OUT)
if FILM:
    sc.frame_start, sc.frame_end = 1, LAST
    aim = bpy.data.objects.new("aim", None)
    sc.collection.objects.link(aim)
    aim.location = mid
    cam.parent = aim
    cam.location = cam.location - mid
    for f, side, near in ((1, -.16, 1.24 if WALK else 1.14), (LAST, .16, 1.12 if WALK else 1.02)):        # a slow drift past the group
        aim.rotation_euler.z = side
        aim.keyframe_insert("rotation_euler", index=2, frame=f)
        aim.scale = (near,) * 3
        aim.keyframe_insert("scale", frame=f)
    if WALK:
        pace = float(opt.get("pace", 1.4)) * LAST / 30
        for o in movers + [aim] + [o for o in bpy.data.objects if o.type == "LIGHT"]:
            y = o.location.y
            for f, d in ((1, 0), (LAST, pace)):
                o.location.y = y - d
                o.keyframe_insert("location", index=1, frame=f)
        nt = g.node_tree                                  # floor lines, so the walking shows
        br, co = nt.nodes.new("ShaderNodeTexBrick"), nt.nodes.new("ShaderNodeTexCoord")
        br.offset, br.inputs["Scale"].default_value, br.inputs["Mortar Size"].default_value = 0, 1, .008
        br.inputs["Brick Width"].default_value = br.inputs["Row Height"].default_value = 1.2
        for q, c in (("Color1", .13), ("Color2", .15), ("Mortar", .05)):
            br.inputs[q].default_value = (c, c * 1.03, c * 1.1, 1)
        nt.links.new(co.outputs["Object"], br.inputs["Vector"])
        nt.links.new(br.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    for o in bpy.data.objects:
        if o.animation_data and o.animation_data.action and (o is aim or WALK and (o in movers or o.type == "LIGHT")):
            for fc in o.animation_data.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
    sc.eevee.taa_render_samples = 12
    sc.render.image_settings.file_format = "FFMPEG"
    sc.render.ffmpeg.format, sc.render.ffmpeg.codec = "MPEG4", "H264"
    sc.render.ffmpeg.constant_rate_factor, sc.render.ffmpeg.gopsize = "HIGH", 24
    bad = touching()
    if bad:
        sys.exit("PROBLEM people touch each other: " + ", ".join(f"{m} and {k} from frame {f[0]}" for (m, k), f in bad.items()))
    if "draft" in a:
        sc.render.resolution_percentage, sc.frame_step = 50, 6
    bpy.ops.render.render(animation=True)
    print("VIDEO OK", OUT)
    sys.exit()
bpy.ops.render.render(write_still=True)
print(f"PEOPLE OK {n} people from {len(set(used))} different parts, {len({(p['face'], p['hair']) for p in people})} different faces and haircuts")
