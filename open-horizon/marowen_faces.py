"""Heads for Marowen people, from the fleet's shared head builder: one face per person, with moving mouth and eyes.

    head_ = give_head(rig, body, "umber", LOOKS[2])      fits a head to a rig from marowen.Body.build and colors the hands to match
    write_tones("marowen_crew")                          skin tone pictures beside the .glb, so a game can vary people

The padded ridge with its rows of beads is the sign of the species and stays on everyone; LOOKS only changes proportions.
"""
import hashlib
import json
import os
import sys
import tempfile

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "tools"))
import head_model  # noqa: E402
from face_species import TONES, dressed  # noqa: E402

TOP, CHIN, NECK = 1.7475, 1.482, 1.385                               # crown with beads, chin, and where the collar hides the neck


def beads(count=17, size=.0105, ridge=.011):
    return [dict(path=[(0, 6), (0, 45), (0, 88), (180, 50), (180, 10)], width=10, height=ridge, mirror=False),
            dict(kind="beads", mat="hair", spine=1, xs=(0,), count=count, size=size, mirror=False),
            dict(kind="beads", mat="hair", spine=1, xs=(.0165,), count=count - 2, size=size * .81)]


# tone and face of the people seen in the ship's rooms; the first is the crew member in marowen_crew.glb
LOOKS = [("amber", {}),
         ("umber", dict(width=.076, height=.111, jaw=.66, nose=dict(size=.012), mouth=dict(lips=.0024), brows=dict(thick=1.6, el=24), signs=beads(20, .0092))),
         ("sand", dict(width=.082, height=.106, jaw=.78, nose=dict(size=.0145, wide=12), brows=dict(thick=2.3, arch=1.6), signs=beads(15, .0118))),
         ("clay", dict(width=.078, height=.110, jaw=.69, eyes=dict(h=.0182), nose=dict(size=.0125, wide=10), signs=beads(18, .0100, .012))),
         ("umber", dict(width=.083, height=.107, jaw=.80, mouth=dict(wide=14.5), nose=dict(size=.014, wide=12.5), signs=beads(16, .0112))),
         ("amber", dict(width=.076, height=.110, jaw=.67, brows=dict(thick=1.7), mouth=dict(lips=.0022), signs=beads(19, .0095))),
         ("clay", dict(width=.081, height=.108, jaw=.76, brows=dict(el=22, thick=2.4), signs=beads(17, .0106, .010))),
         ("sand", dict(width=.077, height=.109, jaw=.68, eyes=dict(h=.0178), nose=dict(size=.0118), signs=beads(19, .0096)))]


def give_head(rig, body, tone="amber", face=None, clips=False, scale=1.0, hair=None):
    """clips adds Mouth_Talk and Blink. scale is the person's size against the crew skeleton."""
    spec = dressed("marowen", tone, hair)
    spec["head"] = dict(spec["head"])
    for k, v in (face or {}).items():
        spec["head"][k] = {**spec["head"].get(k, {}), **v} if isinstance(v, dict) else v
    half = spec["head"]["height"]
    size = (TOP - CHIN) / (2 * half + .018)
    head = built(spec, -(CHIN + half * size - NECK) / size, clips)
    head_model.attach(head, rig, TOP * scale, CHIN * scale, y=.004 * scale)
    head.name = "Head"
    mute_face(head, True)
    if body:                                                         # hands in the same skin
        for slot in body.material_slots:
            if slot.material.name.startswith("Skin"):
                m = slot.material.copy()
                m.name = "Skin"
                m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*spec["skin"], 1)
                slot.link = "OBJECT"
                slot.material = m
    return head


def built(spec, floor, clips):
    """The shared builder needs about 20 s a head, so heads for pictures are kept in the system temp folder and reused."""
    if clips:
        return head_model.build("marowen", spec, floor=floor, clips=True)
    newest = max(os.path.getmtime(os.path.join(HERE, "..", "tools", f)) for f in ("head_model.py", "face.py", "face_species.py"))
    key = hashlib.md5(repr((spec, floor, newest)).encode()).hexdigest()
    path = os.path.join(tempfile.gettempdir(), "marowen_heads", key + ".blend")
    if not os.path.exists(path):
        head = head_model.build("marowen", spec, floor=floor, clips=False)
        head.name = "KeptHead"
        for s in head.material_slots:
            for n in s.material.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image and not n.image.packed_file:
                    n.image.pack()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        bpy.data.libraries.write(path, {head})
        return head
    with bpy.data.libraries.load(path) as (there, here):
        here.objects = ["KeptHead"]
    head = here.objects[0]
    bpy.context.scene.collection.objects.link(head)
    bpy.context.view_layer.update()
    return head


def mute_face(ob, off):
    keys = ob.data.shape_keys if ob.type == "MESH" else None
    if keys and keys.animation_data:
        for t in keys.animation_data.nla_tracks:
            t.mute = off


def express(rig, **values):
    """Sets morph targets for a picture, such as smile=.6."""
    for o in rig.children_recursive:
        if o.type == "MESH" and o.data.shape_keys:
            for k in o.data.shape_keys.key_blocks[1:]:
                k.value = values.get(k.name, 0)


def write_tones(name):
    folder, info = os.path.join(HERE, name + "_tones"), {}
    os.makedirs(folder, exist_ok=True)
    for t in TONES["marowen"]:
        s = dressed("marowen", t)
        m, _ = head_model.palette("t", head_model.colors(s), False)
        im = next(n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image.colorspace_settings.name == "sRGB")
        im.filepath_raw, im.file_format = os.path.join(folder, t + ".png"), "PNG"
        im.save()
        info[t] = dict(face_picture=os.path.basename(folder) + f"/{t}.png", skin_linear=[round(c, 4) for c in s["skin"]], hair_linear=[round(c, 4) for c in s["hair"]])
        bpy.data.materials.remove(m)
    with open(os.path.join(HERE, name + ".tones.json"), "w") as f:
        json.dump(info, f, indent=1)
