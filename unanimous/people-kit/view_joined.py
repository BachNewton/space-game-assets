"""Puts people from all three kits in one picture, assembled the way a game would.

    python run_blender.py view_joined.py <out.png> [group=crew] [count=24] [seed=7] [close] [clip=Idle] [light=1.6] [kit=human]
                                         [build=Broad] [turn=180] [check]
turn: degrees, or several with commas, dealt out in order.   build: everyone gets this one body shape in full.   check: measures the light line against the cloth in four clips and every build.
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

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
import people_roll  # noqa: E402

a = sys.argv[sys.argv.index("--") + 1:]
opt = dict(x.split("=", 1) for x in a if "=" in x)
close, check = "close" in a, "check" in a
KITS = opt.get("kit", "human,explorer,selvane").split(",")
SHAPES = ("Slim", "Broad", "Curvy", "Belly")
n, seed, group = int(opt.get("count", 24)), int(opt.get("seed", 7)), opt.get("group", "crew")
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 30
kits, looks = {}, {}


def load(name):
    old = set(bpy.data.objects)
    d = os.path.join(HERE, name)
    kit = json.load(open(os.path.join(d, "kit.json"), encoding="utf-8"))
    bpy.ops.import_scene.gltf(filepath=os.path.join(d, kit["file"]))
    new = [o for o in bpy.data.objects if o not in old]
    rig = next(o for o in new if o.type == "ARMATURE")
    part = {re.sub(r"\.\d{3}$", "", o.name): o for o in new if o.type == "MESH"}
    for o in part.values():
        o.hide_render = True
        if o.data.shape_keys and o.data.shape_keys.animation_data:
            for t in o.data.shape_keys.animation_data.nla_tracks:
                t.mute = True
    rig.animation_data.action = None
    kits[name] = dict(kit=kit, part=part, tracks={re.sub(r"\.\d{3}$", "", t.name): t for t in rig.animation_data.nla_tracks}, dir=d)


def pose(K, clip, frame):
    for k, t in K["tracks"].items():
        t.mute = k != clip
    sc.frame_set(frame)


def painted(K, m, key, image=None, color=None):
    k = (m.name, K["dir"], key)
    if k not in looks:
        c = m.copy()
        b = next(x for x in c.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
        if image:
            b.inputs["Base Color"].links[0].from_node.image = bpy.data.images.load(os.path.join(K["dir"], image), check_existing=True)
        else:
            b.inputs["Base Color"].default_value = (*color, 1)
        looks[k] = c
    return looks[k]


def baked(o):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    me.transform(o.matrix_world)
    return me


def assemble(K, p, place, turn, clip, frame):
    kit, part = K["kit"], K["part"]
    tone = kit["skin_tones"][p["skin_tone"]]
    names = [kit["outfits"][p["outfit"]]["node"], "Face_" + p["face"]] + [f"Extra_{e}_{p['face']}" for e in p["face_extras"]] + ["Gear_" + g for g in p["gear"]]
    if p["hair"] and kit["hair"][p["hair"]]["node"]:
        names.append(f"Hair_{p['hair']}_{p['face']}")
    pose(K, clip, frame)
    for q in names:
        k = part[q].data.shape_keys
        for b in (k.key_blocks if k else []):
            b.value = p["shape"].get(b.name, 0) if b.name in SHAPES else {"smile": .25, "viseme_aa": .6 if clip == "Talk" else 0}.get(b.name, 0)
    bpy.context.view_layer.update()
    move = Matrix.Translation(place) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Scale(p["height"], 4)
    count = 0
    for q in names:
        me = baked(part[q])
        count += sum(len(f.vertices) - 2 for f in me.polygons)
        for i, m in enumerate(me.materials):
            base = m.name.split(".")[0] if m else ""
            if base == "Skin":
                me.materials[i] = painted(K, m, p["skin_tone"], color=tone["skin_linear"])
            elif q.startswith(("Face_", "Hair_", "Extra_")):
                me.materials[i] = painted(K, m, p["skin_tone"] + p["hair_color"], image=tone["pictures"][p["hair_color"]])
        me.transform(move)
        sc.collection.objects.link(bpy.data.objects.new("P", me))
    return count


def measure(name, K):
    """How far the light line stands clear of the cloth around it. Below zero it has sunk in."""
    for outfit, f in K["kit"]["outfits"].items():
        o, worst, line = K["part"][f["node"]], [], []
        rest = np.array([v.co for v in o.data.vertices])
        for build in ("none", *SHAPES, "Broad+Belly"):
            for b in o.data.shape_keys.key_blocks[1:]:
                b.value = 1 if b.name in build else 0
            for clip in ("Idle", "Run", "Aim", "Sit"):
                end = int(K["tracks"][clip].strips[0].frame_end)
                for frame in sorted({1, end // 3, end * 2 // 3, end}):
                    pose(K, clip, frame)
                    bpy.context.view_layer.update()
                    me = baked(o)
                    kind = [m.name.split(".")[0] for m in me.materials]
                    co = np.array([v.co for v in me.vertices])
                    cloth = [tuple(q.vertices) for q in me.polygons if kind[q.material_index] == "Joined cloth"]
                    tree = BVHTree.FromPolygons([Vector(c) for c in co], cloth)
                    if not line:                                                   # its two outer edges are tucked into the cloth on purpose
                        spot = {i: tuple(np.round(rest[i], 5)) for q in me.polygons if kind[q.material_index] == "Joined seam" for i in q.vertices}
                        used = {}
                        for q in me.polygons:
                            if kind[q.material_index] == "Joined seam":
                                for i, j in zip(q.vertices, [*q.vertices[1:], q.vertices[0]]):
                                    e = frozenset((spot[i], spot[j]))
                                    used[e] = used.get(e, 0) + 1
                        rim = {p for e, c in used.items() if c == 1 for p in e}
                        line = sorted(i for i, p in spot.items() if p not in rim)
                    clear = []
                    for i in line:
                        h = tree.find_nearest(Vector(co[i]))
                        clear.append((Vector(co[i]) - h[0]).dot(h[1]) * 1000)
                    clear = np.array(clear)
                    worst.append((float((clear < .3).mean()), float(clear.min()), float(clear.max()), build, clip, frame))
                    bpy.data.meshes.remove(me)
        for build in ("none", *SHAPES, "Broad+Belly"):
            w = max(q for q in worst if q[3] == build)
            print(f"LINE {name} {outfit} {build}: worst {w[0] * 100:.1f}% of it sunk ({w[4]} frame {w[5]}, {w[1]:.1f} to {w[2]:.1f} mm off the cloth); clips with more than 3%: {sorted({q[4] for q in worst if q[3] == build and q[0] > .03})}", flush=True)
        for b in o.data.shape_keys.key_blocks[1:]:
            b.value = 0


for k in KITS:
    load(k)
if check:
    for k in KITS:
        measure(k, kits[k])
    sys.exit()
share = [n // len(KITS) + (i < n % len(KITS)) for i in range(len(KITS))]
rolled = [[(k, p) for p in people_roll.crew(kits[k]["kit"], c, seed + i, group)] for i, (k, c) in enumerate(zip(KITS, share))]
people = [r[i] for i in range(max(share)) for r in rolled if i < len(r)]
r = random.Random(3)
if n > 7:
    r.shuffle(people)
rows = int(opt.get("rows", 1 if n <= 7 else 2 if n <= 14 else 3))
per = math.ceil(n / rows)
tall, gap = 1.78, .72 if not close else .42
clips = opt.get("clip", "Idle,Idle,Talk,Idle" if not close else "Idle").split(",")
most = 0
turns = opt.get("turn", "0").split(",")
for i, (k, p) in enumerate(people):
    row, col = divmod(i, per)
    x = (col - (per - 1) / 2 + (.5 if row % 2 else 0) - (.25 if rows > 1 else 0)) * gap
    y = row * (1.05 if not close else .7)
    if "build" in opt:
        p["shape"] = {b: float(b in opt["build"]) for b in SHAPES}
    if "gear" in opt:
        p["gear"] = [g for g in opt["gear"].split(",") if g]
    clip = r.choice(clips)
    end = int(kits[k]["tracks"][clip].strips[0].frame_end)
    c = assemble(kits[k], p, Vector((x, y, row * .34)), r.uniform(-.2, .2) - x * .06 + math.radians(float(turns[i % len(turns)])), clip, end if clip == "Sit" else r.randint(1, min(50, end)))
    most = max(most, c)
    if row:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, row * .17))
        s = bpy.context.object
        s.scale = (gap * 1.001, 1.05, row * .34)
        m = bpy.data.materials.get("Step") or bpy.data.materials.new("Step")
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.075, .078, .088, 1)
        s.data.materials.append(m)
g = bpy.data.materials.new("Ground")
g.use_nodes = True
g.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.10, .104, .115, 1)
g.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .7
bpy.ops.mesh.primitive_plane_add(size=80)
bpy.context.object.data.materials.append(g)
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
L = float(opt.get("light", 1.6)) * .85                                              # white cloth needs less than the shared picture tool gives
w.node_tree.nodes["Background"].inputs[0].default_value = (.20, .215, .24, 1)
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
wide = (per + .7) * gap
high = (tall * .45 if close else tall * 1.06) + (rows - 1) * .46
mid = Vector((0, (rows - 1) * .5, (tall * .86 if close else tall * .5) + (rows - 1) * .17))
far = max(wide / (36 / 70), high / (36 / 70 * 9 / 16)) * 1.04
cam.location = mid + Vector((0, -far - (rows - 1) * .3, far * .09))
cam.rotation_euler = (mid - cam.location).to_track_quat("-Z", "Y").to_euler()
sc.render.engine = "BLENDER_EEVEE_NEXT"
sc.eevee.taa_render_samples = 48
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.render.filepath = os.path.abspath(a[0])
bpy.ops.render.render(write_still=True)
print(f"PEOPLE OK {n} people, {len({(k, p['face']) for k, p in people})} different faces, heaviest {most} triangles; stages", sorted(e[-1] for _, p in people for e in p["face_extras"] if e.startswith("joining")),
      "leftovers", sum(any(not e.startswith("joining") for e in p["face_extras"]) for _, p in people))
