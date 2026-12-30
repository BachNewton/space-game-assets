"""Builds the Long Winter's effect models, each its own .glb in effects/.

beam.glb          ward lance beam, 1 m along -Y, made to be stretched
torpedo.glb       the Icebreaker, a 4 m guided torpedo sized for the ship's 0.92 m tubes
tractor_beam.glb  1 m along -Y, nested hexagonal field frames widening away from the emitter
shield.glb        the Drift Wall, polar-light curtains on a skin measured from the ship's own hull, 3 to 7 m out,
                  true scale, origin matching the ship's
shield_cage.glb   the same skin fitted round the ship with its shelter cage extended

Run build_ship.py first: the shields are fitted to long_winter.glb.

Run through the fleet queue: python ../tools/run_blender.py build_effects.py
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from kit import *

fresh(5)
os.makedirs(os.path.join(HERE, "effects"), exist_ok=True)
CORE, HAZE, VEIL = range(len(MATS), len(MATS) + 3)
PINK = (1.0, .13, .17)
MATS.extend([material("Lance core", (1, .45, .45), 0, .5, 4.0, (1, .26, .28)),
             material("Lance haze", (1, .28, .32), 0, 1, 1.6, PINK, .28),
             material("Tractor field", (1, .40, .38), 0, 1, .9, (1, .22, .20), .16)])


def ring(r, y, turn=0, n=6):
    return [Vector((r * math.cos(2 * math.pi * k / n + turn), y, r * math.sin(2 * math.pi * k / n + turn))) for k in range(n)]


def done(root, path):
    unwrap(root)
    export(path, root)
    print("BUILD OK", path, triangles(root), "triangles")


root = empty("WardLance_Beam", None)
bm = bmesh.new()
sweep(bm, [ring(.05, -1, n=12), ring(.05, 0, n=12)], [CORE], (CORE, CORE))
finish(bm, "Beam_Core", root)
bm = bmesh.new()
sweep(bm, [ring(.10, -1), ring(.10, 0)], [HAZE])
sweep(bm, [ring(.17, -1, .52), ring(.17, 0, .52)], [HAZE])
finish(bm, "Beam_Haze", root)
done(root, "effects/beam.glb")

root = empty("Icebreaker_Torpedo", None)
bm = bmesh.new()
f = .76                                               # hexagonal body that slides on the tube's guide rails
sweep(bm, [hexring(.10, -2.0), hexring(.30, -1.86), hexring(.56, -1.42), hexring(f, -.95), hexring(f, 1.35), hexring(.60, 1.62), hexring(.60, 1.70)],
      [SIGNAL, FROST, FROST, FROST, SLATE, SLATE], (SIGNAL, DARK))
for j in range(6):
    m, half = hexface(f, j), f / S3 / 2 - .03
    for a, b, mat in ((-.92, -.72, CORAL), (-.69, -.05, FROST), (-.02, .10, CORAL), (.13, .78, FROST), (.81, 1.32, GREY)):
        tile(bm, m, [(a, -half), (b, -half), (b, half), (a, half)], 0, .016, .008, mat)
    if j % 2 == 0:                                    # seeker ports round the shoulder and steering vanes aft
        tile(bm, m, rect(-.38, 0, .22, .16), .015, .03, .01, DARK)
        block(bm, (1.12, 0, .05), (.42, .028, .11), CORAL, m, .01)
    else:
        lathe(bm, m @ Matrix.Translation((1.05, 0, .012)), [(0, .07), (.04, .06), (.035, .045), (.0, .04)], [SLATE, SLATE, DARK], (None, DARK), 12)
lathe(bm, pointing((0, 1.68, 0), (0, 1, 0)), [(0, .20), (.12, .18), (.30, .26), (.30, .235), (.12, .15)], [SLATE, GREY, SLATE, DARK], (None, SIGNAL), 20)
finish(bm, "Torpedo_Body", root)
nozzle_empty("Exhaust", root, (0, 1.98, 0), (0, 1, 0))
collider("Collision_Torpedo", root, [p for y, w in ((-2, .1), (-.95, f), (1.98, .6)) for p in hexring(w, y)])
done(root, "effects/torpedo.glb")

root = empty("TractorField", None)
bm = bmesh.new()
for a, b, turn in ((.10, .34, 0), (.07, .24, .52)):   # two widening hexagonal curtains
    sweep(bm, [ring(b, -1, turn), ring(a, 0, turn)], [VEIL])
finish(bm, "Tractor_Curtain", root)
bm = bmesh.new()
for i in range(6):                                    # frames that read as rungs when the game stretches or scrolls it
    y = -.08 - i * .17
    r = .10 + .24 * -y
    sweep(bm, [ring(r + .012, y - .012), ring(r + .012, y + .012), ring(r - .012, y + .012), ring(r - .012, y - .012), ring(r + .012, y - .012)], [HAZE] * 4)
finish(bm, "Tractor_Frames", root)
done(root, "effects/tractor_beam.glb")

# ---------------------------------------------------------------- shield, fitted to the hull by measuring it
AROUND, ALONG, GAP, AXIS_Z = 26, 18, 4.8, -3.0


def smooth(a, times):
    for _ in range(times):
        a = (np.roll(a, 1, 1) + 2 * a + np.roll(a, -1, 1)) / 4
        b = np.concatenate([a[:1], a, a[-1:]])
        a = (b[:-2] + 2 * b[1:-1] + b[2:]) / 4
    return a


def measure(points):
    """Radius of the hull round its long axis, by station and direction, widened so nothing falls between samples."""
    y0, y1 = points[:, 1].min(), points[:, 1].max()
    ang, r = np.arctan2(points[:, 2] - AXIS_Z, points[:, 0]), np.hypot(points[:, 0], points[:, 2] - AXIS_Z)
    ys = np.linspace(y0, y1, ALONG)
    out = np.zeros((ALONG, AROUND))
    for i, y in enumerate(ys):
        near = np.abs(points[:, 1] - y) < (y1 - y0) / ALONG * 1.1
        for k in range(AROUND):
            off = np.abs((ang - 2 * np.pi * k / AROUND + np.pi) % (2 * np.pi) - np.pi)
            hit = near & (off < 2 * np.pi / AROUND * 1.1)
            out[i, k] = (r[hit] * np.cos(off[hit])).max() if hit.any() else 3.0
    return ys, out


def samples(objects):
    """Points spread over every triangle, close enough together that flat plates are measured too."""
    deps, pts = bpy.context.evaluated_depsgraph_get(), []
    for ob in objects:
        ev = ob.evaluated_get(deps)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        v = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", v)
        world = np.array(ev.matrix_world)
        v = v.reshape(-1, 3) @ world[:3, :3].T + world[:3, 3]
        t = np.empty(len(me.loop_triangles) * 3, int)
        me.loop_triangles.foreach_get("vertices", t)
        a, b, c = (v[t.reshape(-1, 3)[:, k]] for k in range(3))
        longest = np.max([np.linalg.norm(q, axis=1) for q in (b - a, c - a, c - b)], axis=0)
        steps = np.clip(longest / 1.5, 0, 40).astype(int) + 1
        for n in np.unique(steps):                    # all triangles needing the same spacing at once
            i, j = (q.ravel() for q in np.meshgrid(np.arange(n + 1), np.arange(n + 1)))
            i, j = i[i + j <= n] / n, j[i + j <= n] / n
            k = steps == n
            pts.append((a[k, None] + (b - a)[k, None] * i[:, None] + (c - a)[k, None] * j[:, None]).reshape(-1, 3))
        ev.to_mesh_clear()
    return np.concatenate(pts)


def shell(name, parent, ys, radius, mat, tiles):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    grid = [[bm.verts.new((r * math.cos(2 * math.pi * k / AROUND), y, AXIS_Z + r * math.sin(2 * math.pi * k / AROUND))) for k, r in enumerate(row)]
            for y, row in zip(ys, radius)]
    span = ys[-1] - ys[0]
    for i in range(len(ys) - 1):
        for k in range(AROUND):
            f = bm.faces.new((grid[i][k], grid[i + 1][k], grid[i + 1][(k + 1) % AROUND], grid[i][(k + 1) % AROUND]))
            f.material_index, f.smooth = mat, True
            for loop, (a, b) in zip(f.loops, ((i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1))):
                loop[uv].uv = (b / AROUND * tiles[0], (ys[a] - ys[0]) / span * tiles[1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return finish(bm, name, parent)


ship = bring_in("long_winter.glb")
body = visible_meshes(ship)
body = [o for o in body if not o.name.startswith("BayField")]
scene = bpy.context.scene
fits = []
for path, clip, frame in (("effects/shield.glb", None, 1), ("effects/shield_cage.glb", "ShelterCage_Extend", 120)):
    only(*([clip] if clip else []))
    scene.frame_set(frame)
    fits.append((path, samples(body)))
only()
for ob in [ship, *ship.children_recursive]:
    ob.name = "x_" + ob.name
for ob in [ship, *ship.children_recursive]:
    bpy.data.objects.remove(ob)
h = 512
u, v = np.arange(h) / h, np.arange(h)[:, None] / h
FLOW = energy_material("Shield flow", .55 * np.clip((curtains(h, h, 3, 5, reach=.42, wander=.075) - .24) / .76, 0, 1) ** 1.5, 1.5)
ridge = np.exp(-((((u * 6) % 1) - .5) / .13) ** 2)
ends = np.exp(-v / .10) + np.exp(-(1 - v) / .10)
EDGE = energy_material("Shield edge", np.clip(.06 * ends - .004 + 0 * ridge, 0, .2) * np.ones((h, h)), 1.6)
for path, pts in fits:
    ys, hull = measure(pts)
    fit = smooth(hull, 4) + GAP
    for _ in range(12):                               # push out wherever smoothing left less than 3 m, then soften again
        fit = smooth(np.maximum(fit, hull + 3.6), 1)
    caps = [math.sin(t) for t in (.12, .45, .8, 1.15)]          # rounded ends, 4.5 m past the bow and the emitter
    fwd = [ys[0] - 4.5 * math.sqrt(1 - c * c) for c in caps]
    aft = [ys[-1] + 4.5 * math.sqrt(1 - c * c) for c in caps[::-1]]
    allys = np.array([ys[0] - 4.5, *fwd, *ys, *aft, ys[-1] + 4.5])
    rows = np.array([fit[0] * .01, *[fit[0] * c for c in caps], *fit, *[fit[-1] * c for c in caps[::-1]], fit[-1] * .01])
    root = empty("DriftWall_Shield", None)
    shell("ShieldFlow", root, allys, rows, FLOW, (4, 3))
    shell("ShieldEdge", root, allys, rows + .12, EDGE, (1, 1))
    ang, r = np.arctan2(pts[:, 2] - AXIS_Z, pts[:, 0]) % (2 * np.pi), np.hypot(pts[:, 0], pts[:, 2] - AXIS_Z)
    a, b = ang / (2 * np.pi) * AROUND, np.interp(pts[:, 1], allys, np.arange(len(allys)))
    k0, i0 = a.astype(int) % AROUND, np.minimum(b.astype(int), len(allys) - 2)
    fa, fb = a % 1, b - i0
    at = (rows[i0, k0] * (1 - fa) + rows[i0, (k0 + 1) % AROUND] * fa) * (1 - fb) + (rows[i0 + 1, k0] * (1 - fa) + rows[i0 + 1, (k0 + 1) % AROUND] * fa) * fb
    print(f"CHECK {path} radial gap least {(at - r).min():.2f} m, median over outer hull {np.median((fit - hull)[hull > 8]):.2f} m",
          "OK" if (at - r).min() > .5 else "TOUCHES")
    done(root, path)
    for ob in [*root.children_recursive, root]:
        bpy.data.objects.remove(ob)
print("BUILD OK done")
