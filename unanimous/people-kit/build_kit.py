"""Builds one body's people kit.   python run_blender.py build_kit.py human | explorer | selvane

Runs the shared tools/people_kit.py on <body>/spec.json, after adding what only the Joined have: the lit line, the porcelain
plates, faded ink and scars as face colors, with the line glowing.
"""
import os
import runpy
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "..", "..", "tools")
sys.path.insert(0, TOOLS)
sys.path.insert(0, HERE)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
import face  # noqa: E402
import face_species as FS  # noqa: E402
import head_model as HM  # noqa: E402

kit = sys.argv[sys.argv.index("--") + 1]
for table in (FS.SPECIES, FS.TONES):
    table["explorer"] = table["marowen"]
plain_dressed, plain_palette = FS.dressed, HM.palette


def dressed(name, tone=None, hair=None):
    s = plain_dressed(name, tone, hair)
    k = np.array(s["skin"])
    s["colors"] = dict(sign_joined=((.95, .70, .73), .4, 0), sign_shell=((.70, .675, .67), .22, 0), sign_ink=(k * .50 + np.array((.03, .06, .085)), .6, 0), sign_scar=(k * .70 + np.array((.17, .10, .09)), .45, 0))
    return s


def palette(name, col, clay):
    m, cell = plain_palette(name, col, clay)
    if name != "t":                                                                # the material everything shares; "t" only makes a picture
        i = list(col).index("sign_joined")
        px = np.zeros((32, 32, 4), np.float32)
        px[..., 3] = 1
        px[i // 8 * 4:i // 8 * 4 + 4, i % 8 * 4:i % 8 * 4 + 4, :3] = (1, .78, .81)
        im = bpy.data.images.new(name + "_face_light", 32, 32)
        im.pixels.foreach_set(px.ravel())
        im.pack()
        t = m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image, t.interpolation = im, "Closest"
        b = m.node_tree.nodes["Principled BSDF"]
        m.node_tree.links.new(t.outputs[0], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 1.6
    return m, cell


full_signs = face.Head.sign_parts


def sign_parts(self):
    """The same signs from fewer triangles, so a whole person with gear stays under 40,000."""
    signs, out = self.signs, {}
    ridges = [g for g in signs if g.get("kind", "ridge") == "ridge"]               # these raise the skin the others stand on
    for g in [g for g in signs if g not in ridges]:
        self.signs = [*ridges, g]
        for mat, (v, f) in full_signs(self).items():
            if g["kind"] == "beads":                                               # balls of 8 x 14 points become 7 x 10
                b = v.reshape(-1, 8, 14, 3)
                p0, u0 = np.linspace(.03, np.pi - .03, 8), 2 * np.pi * np.arange(14) / 14
                c = b.mean((1, 2), keepdims=True)
                d = ((b - c) * np.cos(p0)[:, None, None]).sum((1, 2)) / (14 * (np.cos(p0) ** 2).sum())
                e = [((b - c) * (np.sin(p0)[:, None] * w(u0)[None])[..., None]).sum((1, 2)) / ((np.sin(p0)[:, None] * w(u0)[None]) ** 2).sum() for w in (np.cos, np.sin)]
                p, u = np.meshgrid(np.linspace(.03, np.pi - .03, 7), 2 * np.pi * np.arange(10) / 10, indexing="ij")
                q = c + np.cos(p)[None, ..., None] * d[:, None, None] + np.sin(p)[None, ..., None] * (np.cos(u)[None, ..., None] * e[0][:, None, None] + np.sin(u)[None, ..., None] * e[1][:, None, None])
                part = face.join([(k.reshape(-1, 3), face.grid(7, 10)) for k in q])
            elif g["kind"] == "band":                                              # bars of 26 x 14 points become 26 x 7
                b = v.reshape(-1, 26, 14, 3)[:, :, ::2]
                part = face.join([(k.reshape(-1, 3), face.grid(26, 7) + [tuple(range(7))[::-1], tuple(range(25 * 7, 26 * 7))]) for k in b])
            else:
                part = (v, f)
            out[mat] = face.join([out[mat], part]) if mat in out else part
    self.signs = signs
    return out


face.Head.sign_parts = sign_parts
FS.dressed, HM.palette = dressed, palette
sys.argv = [sys.argv[0], "--", os.path.join(HERE, kit, "spec.json")]
runpy.run_path(os.path.join(TOOLS, "people_kit.py"), run_name="__main__")
from raise_line import raise_line  # noqa: E402
raise_line(os.path.join(HERE, kit, f"joined_{kit}_kit.glb"))
