"""Puts a Brannoc head with a moving mouth on a finished body, using the fleet's shared head tool.

Each person differs a little in size, features, hair, skin tone and in the lines on the chin, one for each oath sworn.
"""
import json
import sys

from brannoc import *  # noqa: F401,F403

sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
from head_model import attach, build, colors, palette  # noqa: E402
from face_species import TONES, dressed  # noqa: E402

TOP, CHIN = 1.558, 1.327                                                        # crown and chin on the shared skeleton


def person(tone, tweaks=None, oaths=4, shelf=1.0, hair_color=None, lower=0.0):
    """The species' face in one tone, with one person's own sizes. shelf: how heavy the brow is, near 1. lower: degrees it has sunk with age."""
    s = dressed("brannoc", tone, hair_color)
    h = s["head"] = dict(s["head"])
    for k, v in (tweaks or {}).items():
        h[k] = {**(h.get(k) or {}), **v} if isinstance(v, dict) else v
    plates = [dict(g, high=g["high"] * shelf, area=(*g["area"][:2], g["area"][2] - lower, g["area"][3] - lower)) for g in h["signs"] if g["kind"] == "patch"]
    line = next(g for g in h["signs"] if g["kind"] == "band")
    lines = [dict(line, mirror=False, path=[((i - (oaths - 1) / 2) * 7, e) for _, e in line["path"]]) for i in range(oaths)]
    h["signs"] = plates + lines
    return s


def put_head(rig, spec, name, y=.004, size=1.0, sink=.075, clips=True):
    """Builds the head, fits it to the skeleton's head bone and returns the object. size: this body's scale."""
    h = spec["head"]["height"]
    k = (TOP - CHIN) / (2 * h)
    o = build("brannoc", spec, floor=-(CHIN + h * k - BONES["neck"][0].z - .06 + sink) / k, clips=clips)
    attach(o, rig, TOP * size, CHIN * size, y=y * size)
    o.name = o.data.name = name
    return o


def save_tones(filename):
    """Every skin tone as a picture for the face, with matching colors for the hands and loose hair."""
    base = os.path.splitext(os.path.join(HERE, filename))[0]
    os.makedirs(base + "_tones", exist_ok=True)
    info = {}
    for t in TONES["brannoc"]:
        s = dressed("brannoc", t)
        m, _ = palette("t", colors(s), False)
        im = next(n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image.colorspace_settings.name == "sRGB")
        im.filepath_raw, im.file_format = os.path.join(base + "_tones", t + ".png"), "PNG"
        im.save()
        info[t] = dict(face_picture=os.path.basename(base) + f"_tones/{t}.png", skin_linear=[round(c, 4) for c in s["skin"]], hair_linear=[round(c, 4) for c in s["hair"]])
    with open(base + ".tones.json", "w", encoding="utf-8") as f:
        json.dump(info, f, indent=1)


_TINTS = {}


def tint(objects, tone):
    """Gives one placed copy of a person another skin tone, without touching the shared meshes."""
    if tone not in _TINTS:
        s = dressed("brannoc", tone)
        _TINTS[tone] = {"brannoc_Face": palette("brannoc_" + tone, colors(s), False)[0], "Skin": material("Skin " + tone, s["skin"], 0, .6), "Hair": material("Hair " + tone, s["hair"], 0, .7)}
    for o in objects:
        for slot in o.material_slots:
            m = _TINTS[tone].get(slot.material.name.split(".")[0]) if slot.material else None
            if m:
                slot.link = "OBJECT"
                slot.material = m
