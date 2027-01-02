"""Ilse Koskinen's knitting: a scarf that is never finished, on two needles.

    python ..\\tools\\run_blender.py --shape build_knitting.py

Writes equipment/knitting.glb with two nodes. Work (the left needle with the scarf) hangs on the marker Hand_L, Needle_R on Hand_R, both in the grip frame
of build_equipment.py: Z towards the thumb, -Y past the knuckles. Made for the clip Seated_Knit, where the tips cross and the scarf hangs between the knees.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import materials  # noqa: E402

# the left hand in Seated_Knit, on the floor plan of whoever sits: the scarf hangs straight down in it
HAND = Matrix(((.5871, .2197, -.7791, 0), (-.4324, .8988, -.0725, 0), (.6843, .3794, .6227, 0), (0, 0, 0, 1)))
BEYOND = .135                                    # how far a needle reaches past the middle of the fist
bpy.ops.wm.read_factory_settings(use_empty=True)


def mesh(name, V, F, mat, uv=None, parent=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in V], [], [tuple(map(int, f)) for f in F])
    if uv is not None:
        lay = me.uv_layers.new(name="UVMap")
        lay.data.foreach_set("uv", np.array([uv[i] for f in F for i in f], float).ravel())
    me.materials.append(mat)
    me.polygons.foreach_set("use_smooth", [True] * len(F))
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    ob.parent = parent
    return ob


def needle(name, parent=None):
    """Bamboo, 4.5 mm thick, with a knob at the end and a point at the tip."""
    rows = [(-.172, .0), (-.172, .0045), (-.168, .0062), (-.163, .0062), (-.159, .0045), (-.1585, .00225), (-.06, .00225), (.04, .00225), (BEYOND - .016, .00225), (BEYOND - .006, .0015), (BEYOND, .0004)]
    n = 12
    V = [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z) for z, r in rows for k in range(n)]
    F = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(rows) - 1) for k in range(n)]
    return mesh(name, V, F, WOOD, parent=parent)


WOOD = bpy.data.materials.new("Bamboo")
WOOD.use_nodes = True
b = WOOD.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (.46, .27, .11, 1), .38
WOOL = bpy.data.materials.new("Scarf")
WOOL.use_nodes = True
materials.dress(WOOL, "knit", (.24, .035, .045), relief=2.0)

work, other = needle("Work"), needle("Needle_R")
inv = HAND.inverted()
m, n = 56, 84                                    # across, down
along = HAND.to_3x3() @ Vector((0, 0, 1))
V, uv = [], []
for side in (1, -1):                             # two faces with a thickness between them
    for i in range(n + 1):
        d = i / n
        for j in range(m + 1):
            u = j / m
            top = np.array(along) * (.050 + .066 * u)          # the stitches crowd on the needle
            wide = .066 * (1 - smoothd) + .155 * smoothd if (smoothd := min(1, d * 2.2) ** .7) else .066
            folds = math.sin(u * math.pi * 7 + .6 * math.sin(d * 4)) * .0075 * (1 - .55 * d) * min(1, d * 7)
            x = top[0] * (1 - smoothd) + (-.088 + wide * (.5 - u)) * smoothd
            z0 = top[2] * (1 - smoothd) + .060 * smoothd
            z = z0 - .34 * d                     # down between the knees, a little over the edge of one
            y = top[1] + folds - .030 * min(1, d * 2.5) ** 2 + .016 * math.sin(d * 5) + .010 * math.sin(u * 5 + 2) * d
            lump = .003 * math.sin(u * 9 + d * 17) * d
            V.append(np.array(inv @ Vector((x, y, z + lump))))
            uv.append((u * .10 / materials.tile("knit"), d * .22 / materials.tile("knit")))
V = np.array(V)
half = len(V) // 2
at = lambda s, i, j: s * half + i * (m + 1) + j
F = [(at(0, i, j), at(0, i + 1, j), at(0, i + 1, j + 1), at(0, i, j + 1)) for i in range(n) for j in range(m)]
G = np.zeros((half, 3))
for f in F:
    c = np.cross(V[f[1]] - V[f[0]], V[f[3]] - V[f[0]])
    G[list(f)] += c
G /= np.linalg.norm(G, axis=1, keepdims=True) + 1e-12
V[:half] += G * .0024
V[half:] -= G * .0024
F += [tuple(half + k for k in f[::-1]) for f in F]
rim = [(0, j) for j in range(m)] + [(i, m) for i in range(n)] + [(n, j) for j in range(m, 0, -1)] + [(i, 0) for i in range(n, 0, -1)]
F += [(at(0, *a), at(0, *c), at(1, *c), at(1, *a)) for a, c in zip(rim, rim[1:] + rim[:1])]
mesh("Scarf", V, F, WOOL, uv, work)

bpy.ops.object.select_all(action="SELECT")
path = os.path.join(HERE, "equipment", "knitting.glb")
bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_image_format="AUTO")
print("EXPORTED knitting", sum(len(p.vertices) - 2 for o in bpy.data.objects for p in o.data.polygons), "triangles", round(os.path.getsize(path) / 2 ** 20, 2), "MiB")
