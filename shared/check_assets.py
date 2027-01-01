"""Imports every shared .glb into an empty scene and checks it. Prints one line per file and every PROBLEM found.

    python ..\\tools\\run_blender.py check_assets.py
"""
import glob
import json
import math
import os
import re

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
problems, sizes = [], {}


def need(ok, what):
    if not ok:
        problems.append(what)
        print("PROBLEM", what, flush=True)


def tree(o):
    m = o.matrix_world
    return BVHTree.FromPolygons([m @ v.co for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons])


def standoff(points, normals, solid, far, free):
    """How far above each surface point the collision still blocks a ship, in meters. `free` is the open space above it."""
    steps = np.concatenate([np.geomspace(far / 250, far, 36)]).astype(np.float32)
    inside = np.zeros((len(points), len(steps)), bool)
    for o in solid:
        n = np.array([o.matrix_world.to_3x3() @ p.normal for p in o.data.polygons], np.float32)
        d = (n * np.array([o.matrix_world @ p.center for p in o.data.polygons], np.float32)).sum(1)
        base, rise = points @ n.T - d, normals @ n.T
        for k, h in enumerate(steps):
            inside[:, k] |= (base + h * rise).max(1) < far * 1e-4
    out = ~inside
    first = np.where(out.any(1), out.argmax(1), len(steps) - 1)
    return np.minimum(np.where(first == 0, 0, steps[first]), free)


def pixels(img):
    px = np.zeros(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(px)
    return px.reshape(img.size[1], img.size[0], 4)


lighter = [p for p in sorted(glob.glob(os.path.join(HERE, "*", "*.glb"))) if re.search(r"_LOD\d\.glb$", p)]
for path in sorted(glob.glob(os.path.join(HERE, "*", "*.glb"))):
    if path in lighter:                              # tools/lod.py compares those with the full model when it makes them
        continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    bpy.context.view_layer.update()
    kind, name = os.path.basename(os.path.dirname(path)), os.path.basename(path)[:-4]
    parts = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("Icosphere")]
    solid, shown = [o for o in parts if o.name.startswith("Collision_")], [o for o in parts if not o.name.startswith("Collision_")]
    need(not [o for o in bpy.data.objects if o.name.startswith(("Points", "cutt"))], f"{name}: a leftover helper object")
    tris = {}
    for o in shown:
        need(len(o.data.uv_layers) > 0, f"{name}: {o.name} has no UVs")
        need(len(o.data.materials) > 0, f"{name}: {o.name} has no material")
        need(all(math.isfinite(c) for v in o.data.vertices for c in v.co), f"{name}: {o.name} has broken points")
        key = o.name.split(".")[0] if kind == "asteroids" else "all"
        tris[key] = tris.get(key, 0) + sum(len(p.vertices) - 2 for p in o.data.polygons)
    images = [i for i in bpy.data.images if i.size[0]]
    clips = sorted({t.name for o in bpy.data.objects if o.animation_data for t in o.animation_data.nla_tracks} | {a.name for a in bpy.data.actions if not any(o.animation_data for o in bpy.data.objects)})
    need(images, f"{name}: no textures")
    line = [f"{os.path.getsize(path) / 1e6:.1f} MB", "tris", tris, "images", sorted({tuple(i.size) for i in images}), "collision", len(solid)]
    if kind in ("asteroids", "debris"):
        lack = [k for k in (1, 2, 3) if f"{path[:-4]}_LOD{k}.glb" not in lighter]
        if lack:
            print("WARNING", f"{name}: no lighter version {lack}: run tools/lod.py")
        need(solid, f"{name}: no collision")
        need(not [i for i in images if "normal" in i.name and i.colorspace_settings.name != "Non-Color"], f"{name}: a normal map is read as color")
        body = [o for o in shown if o.name == name or kind == "debris"]
        pts = np.array([o.matrix_world @ v.co for o in body for v in o.data.vertices])
        line += ["size", np.ptp(pts, axis=0).round(1).tolist()]
        sizes[name] = float(np.ptp(pts, axis=0).max())
        for o in body:                               # outward normals: the volume must come out positive
            if kind == "asteroids":
                vol = sum(a.dot(b.cross(c)) for p in o.data.polygons for a, b, c in [[o.data.vertices[i].co for i in p.vertices]] if len(p.vertices) == 3)
                need(vol > 0, f"{name}: {o.name} is inside out")
        if solid:
            hp = np.array([o.matrix_world @ v.co for o in solid for v in o.data.vertices])
            need((np.abs(np.ptp(hp, axis=0) - np.ptp(pts, axis=0)) < .16 * np.ptp(pts, axis=0).max()).all(), f"{name}: collision size {np.ptp(hp, axis=0).round(1)} is far from {np.ptp(pts, axis=0).round(1)}")
    if kind == "asteroids":
        need(name in tris and not [k for k in tris if "_LOD" in k], f"{name}: should hold one body named {name}, not {sorted(tris)}")
        need(len(images) >= 3, f"{name}: {len(images)} textures")
        o = bpy.data.objects[name]         # an invisible wall far from the rock ruins flying close to it
        p, m = np.array([o.matrix_world @ v.co for v in o.data.vertices], np.float32), o.matrix_world.to_3x3()
        normal, far, t = np.array([m @ v.normal for v in o.data.vertices], np.float32), sizes[name] * .25, tree(o)
        hits = [t.ray_cast(Vector(a.tolist()) + Vector(b.tolist()) * far * 1e-3, Vector(b.tolist())) for a, b in zip(p, normal)]
        gap = standoff(p, normal, [c for c in solid if "_gear_" not in c.name], far, np.array([far if h[3] is None else h[3] if h[1].dot(Vector(b.tolist())) < 0 else 0 for h, b in zip(hits, normal)]))
        if name == "mined_out":                      # the tunnel wall is tested by flying through it, below
            a, b = (np.array(bpy.data.objects[f"Tunnel_Entry_{k:02d}"].matrix_world.translation, np.float32) for k in (1, 2))
            d = (b - a) / np.linalg.norm(b - a)
            gap = gap[np.linalg.norm((p - a) - ((p - a) @ d)[:, None] * d, axis=1) > 15.5]
        if name == "contact_binary":                 # faces buried inside the neck, where the two bodies overlap
            gap = gap[~((p[:, 0] > -75) & (p[:, 0] < 0) & (np.hypot(p[:, 1], p[:, 2]) < 100))]
        need(np.percentile(gap, 95) < (.035 if sizes[name] > 150 else .055) * sizes[name] and np.percentile(gap, 99.5) < .13 * sizes[name], f"{name}: collision stands {np.percentile(gap, 95):.1f} m (95%), {gap.max():.1f} m (worst) off the ground")
        line += ["stands off", f"median {np.median(gap):.1f}, 95% {np.percentile(gap, 95):.1f}, worst {gap.max():.1f} m"]
    if name == "mined_out":                          # fly a 14 m wide craft through the bore, against mesh and collision
        a, b = (bpy.data.objects[f"Tunnel_Entry_{k:02d}"].matrix_world.translation for k in (1, 2))
        d, side = (b - a).normalized(), (b - a).orthogonal().normalized()
        for o in shown + solid:
            t = tree(o)
            for k in range(16):
                q = side * math.cos(k * math.pi / 8) * 7 + d.cross(side) * math.sin(k * math.pi / 8) * 7
                need(t.ray_cast(a + q, d, (b - a).length)[0] is None, f"{name}: {o.name} blocks the tunnel")
        need(len([o for o in bpy.data.objects if o.type == "LIGHT"]) >= 5, f"{name}: the tunnel lamps are missing")
        need([o for o in solid if "_gear_" in o.name], f"{name}: the crane has no collision")
        line += ["tunnel", round((b - a).length), "m"]
    if kind == "explosions":
        need(clips == ["Explode"], f"{name}: clips {clips}")
        sc, moved = bpy.context.scene, {}
        with open(os.path.join(HERE, "explosions", "explosions.json")) as f:
            seconds = json.load(f)["explosions"][name]["seconds"]
        fps, last = sc.render.fps, 0
        for t in (0, .5, 1):
            sc.frame_set(math.ceil(t * seconds * fps + fps / 30))      # clips start one 30th of a second in
            moved[t] = max(max(o.matrix_world.to_scale()) for o in shown)
        need(moved[.5] > .01, f"{name}: nothing visible half way")
        need(moved[1] < .01 * max(moved.values()), f"{name}: something is left at the end {moved}")
        line += ["clips", clips, "nodes", len(bpy.data.objects)]
    if kind == "nebulae":
        for img in images:                           # every card's border must be fully clear
            a = pixels(img)[..., 3]
            h, w = a.shape[0] // 4, a.shape[1] // 8
            cells = a.reshape(4, h, 8, w).transpose(0, 2, 1, 3)
            edge = max(cells[..., 0, :].max(), cells[..., -1, :].max(), cells[..., :, 0].max(), cells[..., :, -1].max())
            need(edge < .01, f"{name}: a card edge shows ({edge:.3f})")
        line += ["cards", len([o for o in shown if o.name.startswith("Card_")])]
    print("OK  ", kind, name, *line, flush=True)

for path in sorted(glob.glob(os.path.join(HERE, "nebulae", "*_sky.png"))) + sorted(glob.glob(os.path.join(HERE, "explosions", "*_sheet.png"))):
    img = bpy.data.images.load(path)
    px, name = pixels(img), os.path.basename(path)
    if name.endswith("_sky.png"):
        need(tuple(img.size) == (4096, 2048), f"{name}: {tuple(img.size)}")
        wrap, inside = np.abs(px[:, 0] - px[:, -1]).mean(), np.abs(px[:, 1:65] - px[:, :64]).mean()
        need(wrap < inside * 1.6 + .004, f"{name}: a seam shows ({wrap:.4f} against {inside:.4f})")
        print("OK  ", name, tuple(img.size), f"step across the seam {wrap:.4f}, between ordinary columns {inside:.4f}")
    else:
        T = img.size[0] // 8
        cells = px[..., 3].reshape(8, T, 8, T).transpose(0, 2, 1, 3)
        edge = max(cells[..., 0, :].max(), cells[..., -1, :].max(), cells[..., :, 0].max(), cells[..., :, -1].max())
        need(edge < .03, f"{name}: a frame edge shows ({edge:.3f})")
        need(cells[0, 7].max() == 0, f"{name}: the last frame isn't empty")
        print("OK  ", name, tuple(img.size), "frame", T, f"edge alpha {edge:.3f}")

with open(os.path.join(HERE, "asteroid_field.json")) as f:
    rocks = json.load(f)["asteroids"]
p, s = np.array([r["position"] for r in rocks]), np.array([r["size_m"] for r in rocks])
gap = np.linalg.norm(p[:, None] - p[None], axis=-1) - (s[:, None] + s[None]) / 2
np.fill_diagonal(gap, 1e9)
need(all(r["asset"] in sizes for r in rocks), "field: names an asteroid that isn't there")
need(all(abs(r["scale"] * sizes[r["asset"]] - r["size_m"]) < .03 * r["size_m"] for r in rocks if r["asset"] in sizes), "field: scale and size disagree")
print("OK   field", len(rocks), "rocks, closest pair (bounding spheres)", round(float(gap.min()), 1), "m")
need(gap.min() > 0, "field: two rocks could touch")
print("CHECK DONE,", len(problems), "problems")
