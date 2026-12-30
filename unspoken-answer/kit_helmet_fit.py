"""Measures which haircuts in the people kit fit inside the Selvane suit helmet, and notes it in kit.json.

Run after people_kit.py:  python ../tools/run_blender.py kit_helmet_fit.py

The helmet (build_eva_suit.py) is a barrel around the ear-to-ear axis, so the gap is measured against its inner radius and its sides.
"""
import json
import os
import re

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(HERE, "people-kit")
src = open(os.path.join(HERE, "build_eva_suit.py"), encoding="utf-8").read()
HUB = np.array(eval(re.search(r"^HUB = Vector\((\(.+?\))\)", src, re.M).group(1)))
PROFILE = eval(re.search(r"^PROFILE = (\[.+?\])", src, re.M).group(1))      # how wide the barrel is at each distance from the middle
OUT, RADIUS = zip(*[p for p in PROFILE if p[0] >= 0])
SIDE = .138
bpy.ops.wm.read_factory_settings(use_empty=True)
kit = json.load(open(os.path.join(KIT, "kit.json"), encoding="utf-8"))
bpy.ops.import_scene.gltf(filepath=os.path.join(KIT, kit["file"]))
for o in bpy.data.objects:
    if o.type == "ARMATURE":
        o.data.pose_position = "REST"
bpy.context.view_layer.update()
gaps = {}
for o in bpy.data.objects:
    n = re.sub(r"\.\d{3}$", "", o.name)
    if o.type != "MESH" or not n.startswith(("Hair_", "Face_")):
        continue
    c = np.array([list(o.matrix_world @ v.co) for v in o.data.vertices])
    c = c[c[:, 2] > 1.56]                                    # below this the neck ring opens out
    inner = np.interp(np.abs(c[:, 0]), OUT, RADIUS) - .007
    gap = min((inner - np.hypot(c[:, 1] - HUB[1], c[:, 2] - HUB[2])).min(), SIDE - np.abs(c[:, 0]).max())
    key = n[5:].rsplit("_", 1)[0] if n.startswith("Hair_") else "bare head"
    gaps[key] = min(gaps.get(key, 9), float(gap))
for k, g in gaps.items():
    print("GAP", k, "mm", round(g * 1000, 1))
    if k in kit["hair"]:
        kit["hair"][k]["under_helmet"] = g > .004 and not k.startswith("tail")
        kit["hair"][k]["helmet_gap_mm"] = round(g * 1000, 1)
json.dump(kit, open(os.path.join(KIT, "kit.json"), "w", encoding="utf-8"), indent=1)
print("HELMET OK")
