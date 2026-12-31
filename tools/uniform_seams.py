"""Runs the seams of a draped garment where a tailor would and lays its pieces out flat.

    python tools/run_blender.py tools/uniform_seams.py <folder> tunic|trousers

Each seam is the shortest way along the mesh that stays near a drawn line, so it never zigzags. Replaces the UVs in <piece>.npz.
"""
import heapq
import os
import sys

import bpy
import numpy as np

FOLDER, PIECE = sys.argv[sys.argv.index("--") + 1:][:2]
path = os.path.join(FOLDER, PIECE + ".npz")
d = dict(np.load(path))
fit = np.load(os.path.join(FOLDER, "fit.npz"), allow_pickle=True)
J = {str(k): np.array(v) for k, v in zip(fit["joint_names"], fit["joints"])}
F = [tuple(int(i) for i in f if i >= 0) for f in d["faces"]]
nl = max(max(f) for f in F) + 1
V = d["start"][:nl]
near, count = {i: set() for i in range(nl)}, {}
for f in F:
    for a, b in zip(f, f[1:] + f[:1]):
        near[a].add(b)
        near[b].add(a)
        e = (min(a, b), max(a, b))
        count[e] = count.get(e, 0) + 1
rim = np.zeros(nl, bool)
for (a, b), n in count.items():
    if n == 1:
        rim[[a, b]] = True
seam = set()


def run(a, ends, off):
    """Mark the way from point a to the first of ends. off: how far each point is from the drawn line, in metres."""
    ends = set(np.atleast_1d(ends).tolist())
    best, came, todo = {int(a): 0.0}, {}, [(0.0, int(a))]
    while todo:
        c, i = heapq.heappop(todo)
        if i in ends:
            while i in came:
                seam.add((min(i, came[i]), max(i, came[i])))
                i = came[i]
            return
        if c > best[i]:
            continue
        for j in near[i]:
            n = c + np.linalg.norm(V[i] - V[j]) * (1 + ((off[i] + off[j]) / .016) ** 2)
            if n < best.get(j, 1e9):
                best[j], came[j] = n, i
                heapq.heappush(todo, (n, j))
    raise SystemExit("a seam found no way")


x, y, z = V.T
low = lambda off, among: int(np.flatnonzero(among)[np.argmin(off[among])])
if PIECE == "trousers":
    top = rim & (z > J["shin_L"][2])
    mid = np.abs(x)
    crotch = low(mid * 20 + z, z > J["shin_L"][2])
    front, back = low(mid, top & (y < 0)), low(mid, top & (y > 0))
    run(front, crotch, mid + (y > V[crotch, 1] + .02) * .2)
    run(back, crotch, mid + (y < V[crotch, 1] - .02) * .2)
    for s, t in ((1, "L"), (-1, "R")):
        h, k, f = J["thigh_" + t], J["shin_" + t], J["foot_" + t]
        ax = np.where((z < k[2])[:, None], k + (f - k) * ((k[2] - z) / (k[2] - f[2]))[:, None], h + (k - h) * ((h[2] - z) / (h[2] - k[2]))[:, None])
        leg = x * s > -.004
        dy = np.abs(y - ax[:, 1] - .010)
        out, inn = dy + ((x - ax[:, 0]) * s < 0) * .3 + ~leg * 1.0, dy + ((x - ax[:, 0]) * s > 0) * .3 + ~leg * 1.0
        hem = rim & (z < .3) & leg
        run(low(out, top & leg), low(out, hem), out)
        run(crotch, low(inn, hem), np.where(z > V[crotch, 2] - .05, np.minimum(inn, .02), inn))
else:
    n0 = J["neck"]
    for s, t in ((1, "L"), (-1, "R")):
        sh, el, wr = J["upper_arm_" + t], J["forearm_" + t], J["hand_" + t]
        nrm = np.array([s * .88, 0, -.47])
        c = sh + np.array([-s * .020, 0, .0])
        close = np.linalg.norm(V - c, axis=1) < .17
        off = np.abs((V - c) @ nrm) + ~close * 1.0
        rel = V - c
        topmost = low(off * 4 - rel[:, 2], close)
        bottom = low(off * 4 + rel[:, 2], close & (off < .03))
        fr, bk = low(off * 4 + rel[:, 1], close), low(off * 4 - rel[:, 1], close)
        for a, b, bad in ((topmost, fr, rel[:, 1] > .02), (fr, bottom, rel[:, 1] > .03), (bottom, bk, rel[:, 1] < -.03), (bk, topmost, rel[:, 1] < -.02)):
            run(a, b, off + bad * .5)
        yc = V[bottom, 1]
        side = np.abs(y - yc) + (x * s < .06) * 1.0
        run(bottom, low(side, rim & (z < J["hips"][2]) & (x * s > .06)), side)
        k = np.clip((x * s - .05) / max(abs(V[topmost, 0]) - .05, .01), 0, 1)
        ridge = np.abs(y - (n0[1] + .012 + (V[topmost, 1] - n0[1] - .012) * k)) + (z < J["neck"][2] - .12) * 1.0 + (x * s < 0) * .5
        run(topmost, low(ridge, rim & (z > J["neck"][2] - .03) & (x * s > 0)), ridge)
        # under the sleeve
        a1, a2 = (el - sh) / np.linalg.norm(el - sh), (wr - el) / np.linalg.norm(wr - el)
        up = (V - el) @ (a1 + a2) < 0
        ax, o = np.where(up[:, None], a1, a2), np.where(up[:, None], sh, el)
        r = V - o
        r = r - ax * (r * ax).sum(1, keepdims=True)
        down = np.array([-s * .8, .25, -.55])
        down = down - ax * (ax @ down)[:, None]
        down /= np.linalg.norm(down, axis=1, keepdims=True)
        side_ = np.cross(ax, down)
        under = np.abs((r * side_).sum(1)) + ((r * down).sum(1) < 0) * .3
        cuff = rim & (np.linalg.norm(V - wr, axis=1) < .12)
        run(bottom, low(under, cuff), under)
bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new("m")
me.from_pydata([tuple(p) for p in V], [], F)
ob = bpy.data.objects.new("m", me)
bpy.context.collection.objects.link(ob)
for e in me.edges:
    e.use_seam = tuple(sorted(e.vertices)) in seam
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=.004)
bpy.ops.uv.average_islands_scale()
bpy.ops.uv.pack_islands(margin=.004, rotate=True)
bpy.ops.object.mode_set(mode="OBJECT")
uv = np.empty(len(me.loops) * 2)
me.uv_layers.active.data.foreach_get("uv", uv)
d["uv"] = uv.reshape(-1, 2)
island = np.arange(len(F))                       # count the pieces
by = {}
for k, f in enumerate(F):
    for a, b in zip(f, f[1:] + f[:1]):
        by.setdefault((min(a, b), max(a, b)), []).append(k)
root = lambda i: i if island[i] == i else root(island[i])
sys.setrecursionlimit(100000)
for e, ks in by.items():
    if len(ks) == 2 and e not in seam:
        a, b = root(ks[0]), root(ks[1])
        island[max(a, b)] = min(a, b)
sizes = np.bincount([root(i) for i in range(len(F))])
print("PIECES", sorted(sizes[sizes > 0].tolist()), "UV", uv.min().round(3), uv.max().round(3))
np.savez(path, **d)
