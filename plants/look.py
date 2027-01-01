"""How the materials of plants are shown in Blender: as README.md asks an engine to show them."""
import json
import struct

import bpy


def leaf_material(old, extras, COLOR):
    """The back of a leaf and the light through it, which the file states and Blender's importer drops."""
    t = old.node_tree
    pic = {n.image.name.split(".")[0].rsplit("_", 1)[1]: n.image for n in t.nodes if n.type == "TEX_IMAGE"}
    t.nodes.clear()
    N, L = t.nodes.new, t.links.new
    tex = {}
    for k, im in pic.items():
        tex[k] = N("ShaderNodeTexImage")
        tex[k].image = im
        im.colorspace_settings.name = "sRGB" if k == "color" else "Non-Color"
    va = N("ShaderNodeVertexColor")
    va.layer_name = COLOR[0]

    def mul(a, b):
        x = N("ShaderNodeMix")
        x.data_type, x.blend_type, x.inputs[0].default_value = "RGBA", "MULTIPLY", 1
        for s, v in ((6, a), (7, b)):
            if isinstance(v, tuple):
                x.inputs[s].default_value = v
            else:
                L(v, x.inputs[s])
        x.clamp_result = False
        return x.outputs[2]
    base = mul(tex["color"].outputs[0], va.outputs[0])
    geo = N("ShaderNodeNewGeometry")
    two = N("ShaderNodeMix")
    two.data_type = "RGBA"
    L(geo.outputs["Backfacing"], two.inputs[0])
    L(base, two.inputs[6])
    L(mul(base, (*extras["back_color_factor"], 1)), two.inputs[7])
    nm = N("ShaderNodeNormalMap")
    L(tex["normal"].outputs[0], nm.inputs["Color"])
    sep = N("ShaderNodeSeparateColor")
    L(tex["orm"].outputs[0], sep.inputs[0])
    b = N("ShaderNodeBsdfPrincipled")
    b.inputs["Specular IOR Level"].default_value = .3
    L(two.outputs[2], b.inputs["Base Color"])
    L(sep.outputs[1], b.inputs["Roughness"])
    L(nm.outputs[0], b.inputs["Normal"])
    tr = N("ShaderNodeBsdfTranslucent")
    L(mul(base, (*extras["through_color"], 1)), tr.inputs[0])
    L(nm.outputs[0], tr.inputs["Normal"])
    mix = N("ShaderNodeMixShader")
    mix.inputs[0].default_value = extras["through"]
    share = None
    for u0, v0, u1, v1 in extras.get("solid", []):                     # thick parts let no light through
        uv, xy = N("ShaderNodeUVMap"), N("ShaderNodeSeparateXYZ")
        L(uv.outputs[0], xy.inputs[0])
        inside = None
        for s, op, at in ((0, "GREATER_THAN", u0), (0, "LESS_THAN", u1), (1, "GREATER_THAN", 1 - v1), (1, "LESS_THAN", 1 - v0)):
            c = N("ShaderNodeMath")
            c.operation, c.inputs[1].default_value = op, at
            L(xy.outputs[s], c.inputs[0])
            if inside:
                both = N("ShaderNodeMath")
                both.operation = "MULTIPLY"
                L(inside, both.inputs[0]), L(c.outputs[0], both.inputs[1])
                inside = both.outputs[0]
            else:
                inside = c.outputs[0]
        left = N("ShaderNodeMath")
        left.operation = "SUBTRACT"
        left.inputs[0].default_value = 1
        L(inside, left.inputs[1])
        x = N("ShaderNodeMath")
        x.operation = "MULTIPLY"
        x.inputs[0].default_value = extras["through"]
        if share:
            L(share, x.inputs[0])
        L(left.outputs[0], x.inputs[1])
        share = x.outputs[0]
    if share:
        L(share, mix.inputs[0])
    L(b.outputs[0], mix.inputs[1]), L(tr.outputs[0], mix.inputs[2])
    cut, clear = N("ShaderNodeMixShader"), N("ShaderNodeBsdfTransparent")
    g = N("ShaderNodeMath")
    g.operation, g.inputs[1].default_value = "GREATER_THAN", .5
    L(tex["color"].outputs[1], g.inputs[0]), L(g.outputs[0], cut.inputs[0]), L(clear.outputs[0], cut.inputs[1]), L(mix.outputs[0], cut.inputs[2])
    out = N("ShaderNodeOutputMaterial")
    L(cut.outputs[0], out.inputs[0])
    old.surface_render_method = "DITHERED"
    old.use_transparent_shadow = True
    old.use_backface_culling = False


def bark_material(m, COLOR):
    t = m.node_tree
    b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    src = b.inputs["Base Color"].links[0].from_socket
    if src.node.type != "TEX_IMAGE":
        return
    va, x = t.nodes.new("ShaderNodeVertexColor"), t.nodes.new("ShaderNodeMix")
    va.layer_name = COLOR[0]
    x.data_type, x.blend_type, x.inputs[0].default_value = "RGBA", "MULTIPLY", 1
    t.links.new(src, x.inputs[6]), t.links.new(va.outputs[0], x.inputs[7]), t.links.new(x.outputs[2], b.inputs["Base Color"])


def glass_material(m, extras, least=.05):
    """Clear in the middle, reflecting toward its edge."""
    t = m.node_tree
    t.nodes.clear()
    N, L = t.nodes.new, t.links.new
    face, power, scale, mix, out = N("ShaderNodeLayerWeight"), N("ShaderNodeMath"), N("ShaderNodeMath"), N("ShaderNodeMixShader"), N("ShaderNodeOutputMaterial")
    face.inputs[0].default_value = .5                                  # facing: 0 toward the eye, 1 at the edge
    power.operation, scale.operation = "POWER", "MULTIPLY_ADD"
    power.inputs[1].default_value, scale.inputs[1].default_value, scale.inputs[2].default_value = extras["edge_power"], extras["edge"], least
    shine = N("ShaderNodeBsdfGlossy")
    shine.inputs["Roughness"].default_value = .03
    L(face.outputs["Facing"], power.inputs[0]), L(power.outputs[0], scale.inputs[0]), L(scale.outputs[0], mix.inputs[0]), L(N("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1]), L(shine.outputs[0], mix.inputs[2]), L(mix.outputs[0], out.inputs[0])
    m.surface_render_method, m.use_transparent_shadow = "BLENDED", True


def extras(path):
    """What the file says about its leaves."""
    raw = open(path, "rb").read()
    head = json.loads(raw[20:20 + struct.unpack("<I", raw[12:16])[0]])
    return next(m["extras"] for m in head["materials"] if m.get("alphaMode") == "MASK")
