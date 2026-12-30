"""Fits the shared Lorune head (tools/head_model.py) to a character built by build_character.py, and exports the result.

The script lines on the temple are redrawn with far fewer triangles, and skin that the hair always covers is left out.
"""
import json
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
sys.dont_write_bytecode = True
from face import Head
from face_species import TONES, dressed
from head_model import attach, build, colors, palette

CHIN, TOP = 1.410, 1.724                           # metres on the standard skeleton


def fit(rig, tone=None, tweaks=None, floor_z=1.352, y=-.050, chin=CHIN, top=TOP, name="Lorune_Head"):
    """tweaks change one person's face, as head= does in new_head.py. floor_z: where the collar hides the end of the neck."""
    spec = dressed("lorune", tone)
    spec["head"] = dict(spec["head"])
    for k, v in (tweaks or {}).items():
        spec["head"][k] = spec["head"].get(k, {}) | v if isinstance(v, dict) and isinstance(spec["head"].get(k), dict) else v
    half = spec["head"]["height"]
    size = (top - chin) / (2 * half + .010)
    ob = build("lorune", spec, floor=-(chin + half * size - floor_z) / size)
    trim(ob, spec)
    ob["scale_used"] = attach(ob, rig, top, chin, y=y)
    ob.name = ob.data.name = name
    ob["tone"] = tone or "mid"
    return ob, spec["skin"]


def trim(ob, spec):
    me = ob.data
    _, cell = palette("probe", colors(spec), False)
    uv = me.uv_layers[0].data
    part = {}
    for p in me.polygons:
        u = uv[p.loop_start].uv
        part[p.index] = min(cell, key=lambda k: (cell[k][0] - u.x) ** 2 + (cell[k][1] - u.y) ** 2)
    co = [v.co.copy() for v in me.vertices]
    hair = BVHTree.FromPolygons(co, [p.vertices[:] for p in me.polygons if part[p.index] in ("hair",)])
    under = {}
    for p in me.polygons:
        if part[p.index] == "skin":
            for i in p.vertices:
                if i not in under:
                    d = co[i].normalized()
                    under[i] = hair.ray_cast(co[i] - d * .001, d, .035)[0] is not None
    open_ = {i for p in me.polygons if part[p.index] == "skin" and not all(under[i] for i in p.vertices) for i in p.vertices}
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    layer = bm.loops.layers.uv[0]
    mark = Vector(cell["sign_dark2"])
    gone = [bm.faces[i] for i, k in part.items() if k == "sign_dark2" or (k == "skin" and not any(j in open_ for j in me.polygons[i].vertices))]
    gone += [f for f in bm.faces if f not in set(gone) and f.calc_area() < 1e-10]
    bmesh.ops.delete(bm, geom=list(set(gone)), context="FACES")
    neck_skin(bm, me, part, spec)
    h, r = Head(**spec["head"]), .0010             # one low three-sided stroke for each line of script
    keys, deform = list(bm.verts.layers.shape.values()), bm.verts.layers.deform.verify()
    for sign in spec["head"]["signs"]:
        if sign.get("mat") != "dark2":
            continue
        (a0, e0), (a1, e1) = sign["path"][0], sign["path"][-1]
        for m in (1, -1):
            c = [Vector(h.on(m * (a0 + (a1 - a0) * t), e0 + (e1 - e0) * t, .0002)) for t in (0, .5, 1)]
            along = (c[2] - c[0]).normalized()
            out = c[1].normalized()
            side = along.cross(out).normalized()
            rows = [[bm.verts.new(p + side * r), bm.verts.new(p + out * r * .8), bm.verts.new(p - side * r)] for p in c]
            for v in (v for row in rows for v in row):
                v[deform][0] = 1.0
                for k in keys:
                    v[k] = v.co
            for a, b in zip(rows, rows[1:]):
                for i, j in ((0, 1), (1, 2)):
                    f = bm.faces.new((a[i], a[j], b[j], b[i]))
                    f.normal_update()
                    if f.normal.dot(out) < 0:
                        f.normal_flip()
                    f.smooth = True
                    for l in f.loops:
                        l[layer].uv = mark
    bm.to_mesh(me)
    bm.free()


def neck_skin(bm, me, part, spec):
    """The neck below the jaw becomes one even round column in every mouth shape, so it shades without creases."""
    top, full = -spec["head"]["height"] * 1.02, -spec["head"]["height"] * 1.22
    ids = {i for p in me.polygons if part[p.index] == "skin" for i in p.vertices}
    vs = [v for v in bm.verts if v.index in ids and v.co.z < top and v.is_valid]
    low = [v.co for v in vs if v.co.z < full] or [v.co for v in vs]
    cy = (min(p.y for p in low) + max(p.y for p in low)) / 2
    r = max(abs(p.x) for p in low)
    for v in vs:
        for k in bm.verts.layers.shape.values():
            p = v[k]
            u = min(max((top - p.z) / (top - full), 0), 1)
            u = u * u * (3 - 2 * u)
            d = Vector((p.x, p.y - cy, 0))
            if d.length > 1e-5:
                q = d.normalized() * r
                v[k] = Vector((p.x + (q.x - p.x) * u, p.y + (q.y + cy - p.y) * u, p.z))
        v.co = v[bm.verts.layers.shape["Basis"]]


def export(path, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_animations=True, export_animation_mode="NLA_TRACKS",
                              export_morph=True, export_apply=False, export_skins=True, export_extras=True, export_optimize_animation_size=False)
    folder, info = os.path.splitext(path)[0] + "_tones", {}
    os.makedirs(folder, exist_ok=True)
    for t in TONES["lorune"]:
        s = dressed("lorune", t)
        m, _ = palette("t", colors(s), False)
        im = next(n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image.colorspace_settings.name == "sRGB")
        im.filepath_raw, im.file_format = os.path.join(folder, t + ".png"), "PNG"
        im.save()
        info[t] = dict(face_picture=os.path.basename(folder) + f"/{t}.png", skin_linear=[round(c, 4) for c in s["skin"]], hair_linear=[round(c, 4) for c in s["hair"]])
    json.dump(info, open(os.path.splitext(path)[0] + ".tones.json", "w", encoding="utf-8"), indent=1)


def merge(body, head):
    """For posing scenes in the .blend only: one mesh with the resting face, so a picture needs a single object."""
    if head.data.shape_keys:
        head.shape_key_clear()
    bpy.ops.object.select_all(action="DESELECT")
    head.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()


def skin_color(mats, color):
    for m in mats:
        if m.name.split(".")[0] == "Skin":
            m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*color, 1)


def triangles(*obs):
    return sum(len(p.vertices) - 2 for o in obs if o.type == "MESH" for p in o.data.polygons)
