"""Runs the fleet's people_kit.py with one addition: hair worn as beads along the head ridge counts as a haircut.

    python ../../tools/run_blender.py build_kit.py spec.json

In the spec a bead style is {"kind": "beads", "rows": [...]}. A row runs over the crown from front to back:
  x        metres from the middle line          at        [first, last] degrees: 0 forehead, 90 crown, 180 back of the head
  count    beads in the row                     size      radius in metres, or [front, back], or [front, middle, back]
  skip     leaves out every nth bead            zigzag    metres each bead steps aside, left and right in turn
  glass    {bead number: color}, one of GLASS below; counts from the forehead, negative from the back
"""
import json
import os
import runpy
import sys

import bpy
import numpy as np

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools")
sys.path.insert(0, TOOLS)
import face  # noqa: E402
import head_model  # noqa: E402
from face_species import SPECIES  # noqa: E402

GLASS = dict(shell=((.80, .72, .58), .35, 0), sea=((.05, .30, .30), .15, 0), amber=((.80, .33, .03), .15, 0), brass=((.70, .42, .12), .3, 1))
SPECIES["marowen"]["colors"] = {"bead_" + k: v for k, v in GLASS.items()}
RINGS, SIDES = 6, 9
PER_BEAD = (RINGS - 1) * SIDES + 2


def beads(hair):
    """Every bead as (degrees over the crown, metres aside, radius, glass or None)."""
    out = []
    for r in hair["rows"]:
        n, size = r["count"], np.atleast_1d(r["size"])
        glass = {int(k) % n: v for k, v in r.get("glass", {}).items()}
        for i, u in enumerate(np.linspace(*r["at"], n)):
            if r.get("skip") and i % r["skip"] == r["skip"] - 1:
                continue
            s = float(np.interp(i / max(n - 1, 1), np.linspace(0, 1, len(size)), size))
            out.append((u, r["x"] + r.get("zigzag", 0) * (1 if i % 2 else -1), s, glass.get(i)))
    return out


def bead_part(self, drop=0):
    items = []
    t, p = np.meshgrid(np.linspace(0, 2 * np.pi, SIDES, endpoint=False), np.linspace(.25, np.pi - .25, RINGS))
    ball = np.stack([np.sin(p) * np.cos(t), np.sin(p) * np.sin(t), np.cos(p)], -1).reshape(-1, 3)
    faces = face.grid(RINGS, SIDES) + [tuple(range(SIDES))[::-1], tuple(range((RINGS - 1) * SIDES, RINGS * SIDES))]
    for u, x, s, _ in beads(self.hair):
        d = np.array([x / .1, -np.cos(np.radians(u)), np.sin(np.radians(u))])
        d /= np.linalg.norm(d)
        items.append((d * (self.radius(d[None])[0] + s * .15) + ball * s, faces))
    return face.join(items)


cap, plain = face.Head.hair_part, head_model.build
face.Head.hair_part = lambda self, drop=0: bead_part(self, drop) if self.hair.get("kind") == "beads" else cap(self, drop)


def build(name, spec=None, **k):
    o = plain(name, spec, **k)
    hair, only = ((spec or {}).get("head") or {}).get("hair"), k.get("only")
    if hair and hair.get("kind") == "beads" and only and only("hair") and not only("skin"):
        cell, uv = k["mat"][1], o.data.uv_layers["UVMap"].data
        colors = [g for *_, g in beads(hair)]
        assert len(o.data.polygons) == PER_BEAD * len(colors)
        for q in o.data.polygons:
            g = colors[q.index // PER_BEAD]
            if g:
                for i in q.loop_indices:
                    uv[i].uv = cell["bead_" + g]
    return o


head_model.build = build
run = runpy.run_path(os.path.join(TOOLS, "people_kit.py"), run_name="__main__")

# people_kit judges helmets by the old head's surface, which has gaps between its beads; this measures the suit's own helmet
MIDDLE, INSIDE = np.array([0, .004, 1.612]), np.array([.178, .187, .187]) - .012         # HC, HR and shell from build_eva_suit.py
path = os.path.join(os.path.dirname(os.path.abspath(sys.argv[-1])), "kit.json")
with open(path, encoding="utf-8") as f:
    kit = json.load(f)
room = {}
for o in bpy.data.objects:
    if o.name.startswith("Hair_"):
        q = (np.array([v.co for v in o.data.vertices]) - MIDDLE) / INSIDE
        room.setdefault(o.name[5:].rsplit("_", 1)[0], []).append((1 - np.linalg.norm(q, axis=1).max()) * INSIDE.min())
for style, h in kit["hair"].items():
    h["under_helmet"] = bool(min(room.get(style, [1])) > .005)
with open(path, "w", encoding="utf-8") as f:
    json.dump(kit, f, indent=1)
print("HELMET room above each style (mm):", {k: round(min(v) * 1000) for k, v in room.items()})
