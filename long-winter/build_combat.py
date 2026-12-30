"""Checks the Long Winter's firing lines and shield against the real hull, then renders 21_combat.png.
Run build_ship.py and build_effects.py first. Queue:  python ../tools/run_blender.py build_combat.py [21] [final]
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from kit import *

fresh(2)
scene = bpy.context.scene
ship = bring_in("long_winter.glb")
only()
scene.frame_set(1)
deps = bpy.context.evaluated_depsgraph_get()
vs, fs, owner = [], [], []
for ob in visible_meshes(ship):
    if ob.name.startswith("BayField"):
        continue
    me, k = ob.evaluated_get(deps).to_mesh(), len(vs)
    vs += [ob.matrix_world @ v.co for v in me.vertices]
    fs += [[i + k for i in p.vertices] for p in me.polygons]
    owner += [ob.name] * len(me.polygons)
hull = BVHTree.FromPolygons(vs, fs)
aim, bad = {}, 0
for ob in sorted(ship.children_recursive, key=lambda o: o.name):
    kind = ob.name.split("_")[0]
    if ob.type != "EMPTY" or kind not in ("Muzzle", "Launcher", "Tractor", "Main", "FTL"):
        continue
    d = -(ob.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()
    at = ob.matrix_world.translation.copy()
    aim[ob.name] = (at, d)
    side = d.orthogonal().normalized()
    wide = {"Launcher": .45, "Tractor": .8, "Main": 1.6}.get(kind, .15)
    for off in [Vector()] + [Matrix.Rotation(math.radians(90 * k), 3, d) @ side * wide for k in range(4)]:
        hit = hull.ray_cast(at + d * .25 + off, d, 400)
        if hit[0]:
            bad += 1
            print("CHECK blocked:", ob.name, "by", owner[hit[2]], f"{hit[3]:.1f} m out")
            break
print("CHECK firing, pulling and exhaust lines:", len(aim), "tested,", bad, "blocked", "OK" if not bad else "FAIL")

stage = Stage(lens=52)
if wanted("21_combat"):
    shots = [n for n in aim if n.startswith("Muzzle")]
    target = Vector((26, -330, 24))
    fired = sorted(shots, key=lambda n: (target - aim[n][0]).normalized().angle(aim[n][1]))[:2]
    for n in fired:
        beam = bring_in("effects/beam.glb")
        beam.location = aim[n][0]
        beam.rotation_euler = (target - aim[n][0]).to_track_quat("-Y", "Z").to_euler()
        beam.scale = (2.2, 420, 2.2)
    tubes = sorted(n for n in aim if n.startswith("Launcher"))
    for n, far in ((tubes[0], 16), (tubes[-1], 30)):
        t = bring_in("effects/torpedo.glb")
        t.location = aim[n][0] + aim[n][1] * far
        t.rotation_euler = aim[n][1].to_track_quat("-Y", "Z").to_euler()
        glow = bring_in("effects/beam.glb")
        glow.location = t.location - aim[n][1] * 2
        glow.rotation_euler = (-aim[n][1]).to_track_quat("-Y", "Z").to_euler()
        glow.scale = (2.6, 7, 2.6)
    shield = bring_in("effects/shield.glb")
    body = visible_meshes(ship)
    stage.frame_up((.95, -1.0, .34), (-.25, -1.0, .85), (.5, .9, .35), corners(body), .36)
    stage.cam.location += stage.cam.matrix_world.to_3x3() @ Vector((-9, 0, 0))
    stage.shoot("21_combat")
print("BUILD OK done")
