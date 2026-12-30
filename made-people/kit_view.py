"""Pictures of people from one or more finished kits together, and a fit check for the Tenders' parts.

    python ..\\tools\\run_blender.py kit_view.py <out.png> people-kit-likewise:away_team:3:7 people-kit-tenders:away_team:3:7 [close] [clip=Idle,Talk] [rows=1] [light=1.6]
    python ..\\tools\\run_blender.py kit_view.py check
kit:group:count:seed, or kit:<file.json> for a list of people written out by hand. People from different kits stand in turn.
"""
import itertools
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

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import people_roll

a = sys.argv[sys.argv.index("--") + 1:]
opt = dict(x.split("=", 1) for x in a if re.match(r"^\w+=", x))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 30
strip = lambda n: re.sub(r"\.\d{3}$", "", n)


class Kit:
    def __init__(self, folder):
        self.dir = os.path.join(HERE, folder)
        self.kit = json.load(open(os.path.join(self.dir, "kit.json"), encoding="utf-8"))
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(self.dir, self.kit["file"]))
        new = [o for o in bpy.data.objects if o not in before]
        self.rig = next(o for o in new if o.type == "ARMATURE")
        self.part = {strip(o.name): o for o in new if o.type == "MESH"}
        for o in self.part.values():
            o.hide_render = True
            if o.data.shape_keys and o.data.shape_keys.animation_data:
                for t in o.data.shape_keys.animation_data.nla_tracks:
                    t.mute = True
        self.tracks = {strip(t.name): t for t in self.rig.animation_data.nla_tracks}
        self.rig.animation_data.action = None
        self.looks = {}

    def pose(self, clip, frame):
        for n, t in self.tracks.items():
            t.mute = n != clip
        sc.frame_set(frame)
        bpy.context.view_layer.update()

    def painted(self, m, key, image=None, color=None):
        k = (m.name, key)
        if k not in self.looks:
            n = self.looks[k] = m.copy()
            b = next(x for x in n.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
            if image:
                b.inputs["Base Color"].links[0].from_node.image = bpy.data.images.load(os.path.join(self.dir, image), check_existing=True)
            else:
                b.inputs["Base Color"].default_value = (*color, 1)
        return self.looks[k]

    def names(self, p):
        k = self.kit
        out = [k["outfits"][p["outfit"]]["node"], "Face_" + p["face"]] + [f"Extra_{e}_{p['face']}" for e in p["face_extras"]] + ["Gear_" + g for g in p["gear"]] + [f"Rank_{p['outfit']}_{i + 1}" for i in range(p["rank"])]
        return out + ([f"Hair_{p['hair']}_{p['face']}"] if p["hair"] and k["hair"][p["hair"]]["node"] else [])

    def place(self, p, at, turn, clip, frame):
        self.pose(clip, frame)
        tone, names = self.kit["skin_tones"][p["skin_tone"]], self.names(p)
        for n in names:
            keys = self.part[n].data.shape_keys
            for b in keys.key_blocks if keys else []:
                b.value = p["shape"].get(b.name, 0) if b.name in ("Slim", "Broad", "Curvy", "Belly") else {"smile": .35, "viseme_aa": .6 if clip == "Talk" else 0}.get(b.name, 0)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        for n in names:
            me = bpy.data.meshes.new_from_object(self.part[n].evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
            me.transform(Matrix.Translation(at) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Scale(p["height"], 4) @ self.part[n].matrix_world)
            for i, m in enumerate(me.materials):
                base = strip(m.name) if m else ""
                if base == "Skin":
                    me.materials[i] = self.painted(m, p["skin_tone"], color=tone["skin_linear"])
                elif base in p["dyes"]:
                    me.materials[i] = self.painted(m, p["dyes"][base], color=self.kit["dye_colors"][p["dyes"][base]])
                elif m and n.startswith(("Face_", "Hair_", "Extra_")):
                    me.materials[i] = self.painted(m, p["skin_tone"] + p["hair_color"], image=tone["pictures"][p["hair_color"]])
            o = bpy.data.objects.new("P", me)
            sc.collection.objects.link(o)


def check():
    """Counts places where parts that move against each other cut in, through whole clips, and compares them with the first Tender's own parts."""
    k = Kit("people-kit-tenders")
    P = k.part
    fam = lambda s: [n for n in P if n.startswith(s)]
    arms = {t: [n for n in fam("Gear_arm_") if n.endswith(t)] for t in "LR"}
    hands = {t: [n for n in fam("Gear_hand_") if n.endswith(t)] for t in "LR"}
    back = ["Gear_cargo", "Gear_mast", "Gear_thruster", "Gear_planter"]
    pairs = [(x, y) for x in fam("Face_") + fam("Extra_") for y in fam("Body_") + back + ["Gear_scarf"] if not y.startswith("Body_duty")]
    pairs += [(x, y) for x in arms["L"] + arms["R"] + hands["L"] + hands["R"] for y in [n for n in fam("Body_") if not n.startswith("Body_duty")] + back + fam("Gear_belt")]
    pairs += [(x, y) for x in fam("Hair_") + fam("Extra_") for y in back]
    pairs += [(x, y) for x in hands["L"] + hands["R"] for y in fam("Gear_legs")]
    pairs += [(x, y) for x in fam("Gear_belt") for y in fam("Gear_legs")]
    rest, worst = {}, {}
    for clip, frames in [("Idle", (1,)), ("Idle", (30,)), ("Walk", range(2, 32, 6)), ("Run", range(2, 22, 4)), ("Sit", (20, 40)), ("Console", (10, 40)), ("Talk", (15, 45, 75)), ("Work", (10, 40)), ("Greeting", (25, 45)), ("Aim", (20,))]:
        for f in frames:
            k.pose(clip, f)
            dg = bpy.context.evaluated_depsgraph_get()
            tree = {n: BVHTree.FromObject(P[n], dg) for n in {x for q in pairs for x in q}}
            mats = {n: P[n].matrix_world for n in tree}
            for x, y in pairs:
                hit = len(tree[x].overlap(tree[y]))
                if hit > worst.get((x, y), (0,))[0]:
                    worst[x, y] = (hit, clip, f)
    base = {}
    kind = lambda n: "_".join(n.split("_")[:2])
    for (x, y), w in sorted(worst.items(), key=lambda q: -q[1][0]):
        base.setdefault((kind(x) if x.startswith("Gear") else x.split("_")[0] + ("_" + x.split("_")[1] if x.startswith(("Extra", "Hair")) else ""), y), []).append((w, x))
    for (x, y), v in sorted(base.items()):
        print("TOUCHES", x, "with", y, "| worst", v[0][0], v[0][1], "| all", [(n.split("_", 2)[-1], w[0]) for w, n in v][:8])
    print("CHECK done", len(pairs), "pairs")


def picture():
    close = "close" in a
    crews, r = [], random.Random(5)
    for spec in [x for x in a[1:] if ":" in x and not re.match(r"^\w+=", x)]:
        bits = spec.split(":")
        k = Kit(bits[0])
        crews.append([(k, p) for p in (json.load(open(":".join(bits[1:]), encoding="utf-8")) if spec.endswith(".json") else people_roll.crew(k.kit, int(bits[2]), int(bits[3]), bits[1]))])
    people = [q for row in itertools.zip_longest(*crews) for q in row if q]
    n = len(people)
    rows = int(opt.get("rows", 1 if n <= 7 else 2 if n <= 14 else 3))
    per, tall = math.ceil(n / rows), 1.81
    gap = float(opt.get("gap", .80 if not close else .46))
    clips = opt.get("clip", "Idle,Idle,Talk,Console" if not close else "Idle").split(",")
    for i, (k, p) in enumerate(people):
        row, col = divmod(i, per)
        x, y = (col - (per - 1) / 2 + (.5 if row % 2 else 0) - (.25 if rows > 1 else 0)) * gap, row * (1.05 if not close else .7)
        clip = r.choice(clips) if "order" not in opt else clips[i % len(clips)]
        clip = "Idle" if row < rows - 1 and clip == "Console" else clip
        k.place(p, Vector((x, y, row * .34)), float(opt["turn"]) if "turn" in opt else r.uniform(-.25, .25) - x * .06, clip, int(opt.get("frame", r.randint(1, 50))))
        if row:
            bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, row * .17))
            bpy.context.object.scale = (gap * 1.001, 1.05, row * .34)
            bpy.context.object.data.materials.append(plain("Step", (.11, .115, .125)))
    bpy.ops.mesh.primitive_plane_add(size=80)
    bpy.context.object.data.materials.append(plain("Ground", (.13, .135, .145)))
    w = sc.world = bpy.data.worlds.new("w")
    w.use_nodes = True
    L = float(opt.get("light", 1.6))
    w.node_tree.nodes["Background"].inputs[0].default_value, w.node_tree.nodes["Background"].inputs[1].default_value = (.20, .215, .24, 1), .9 * L
    for at, power, size in (((-4, -7, 6), 620, 4), ((6, -5, 4), 240, 5), ((0, 9, 7), 500, 5)):
        l = bpy.data.lights.new("l", "AREA")
        l.energy, l.size = power * L * (per * gap / 5) ** 1.2 + 60 * L, size
        o = bpy.data.objects.new("l", l)
        sc.collection.objects.link(o)
        o.location = Vector(at) * max(1, per * gap / 6)
        o.rotation_euler = (Vector((0, 1, tall * .6)) - o.location).to_track_quat("-Z", "Y").to_euler()
    cam = sc.camera = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    cam.data.lens = 70
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    high = (tall * .45 if close else tall * 1.12) + (rows - 1) * .46
    mid = Vector((0, (rows - 1) * .5, (tall * .86 if close else tall * .5) + (rows - 1) * .17))
    far = max((per + .7) * gap / (36 / 70), high / (36 / 70 * 9 / 16)) * 1.04
    cam.location = mid + Vector((0, -far - (rows - 1) * .3, far * .09))
    cam.rotation_euler = (mid - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.engine, sc.eevee.taa_render_samples = "BLENDER_EEVEE_NEXT", 48
    sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"
    sc.render.filepath = os.path.abspath(a[0])
    bpy.ops.render.render(write_still=True)
    print("SHOT", a[0], n, "people")


def plain(name, color):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*color, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .7
    return m


check() if a[0] == "check" else picture()
