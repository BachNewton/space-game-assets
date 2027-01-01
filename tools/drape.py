"""Hangs the clothes of tailor.py on the body as real cloth, in the poses that a person spends time in.

    python tools/run_blender.py tools/drape.py <folder> tunic|trousers        trousers first: the tunic falls over them

The cloth starts as it was cut, the body moves into each pose of garment_poses.json, and the cloth follows, folds and comes to rest. Writes
<folder>/<piece>_hung.npz: where every point lies in each pose. sew.py turns that into the shape of the clothes
and into shapes for the joints. quality, stretch, shear, bend, loose and self can be given as name=value, for other cloth.
"""
# farm below: *.npz *.json
import os
import struct
import sys
import time

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
FOLDER, PIECE, *REST = sys.argv[sys.argv.index("--") + 1:]
FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), FOLDER)        # Blender on a runner of GitHub looks up short paths elsewhere
OPT = dict(a.split("=", 1) for a in REST)
cutd = np.load(os.path.join(FOLDER, PIECE + "_cut.npz"), allow_pickle=True)
plan = np.load(os.path.join(FOLDER, PIECE + "_plan.npz"))      # tailor.py's: the way of every point of body and cloth, frame by frame
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def moving(name, frames, F):
    """A mesh whose points follow a path, frame by frame."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in frames[0]], [], [tuple(int(i) for i in f if i >= 0) for f in F])
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    path = os.path.join(FOLDER, f"_{PIECE}_{name}_{os.getpid()}.pc2")
    with open(path, "wb") as f:
        f.write(struct.pack("<12siiffi", b"POINTCACHE2\0", 1, len(me.vertices), 1.0, 1.0, len(frames)))
        frames.astype("<f4").tofile(f)
    m = ob.modifiers.new("path", "MESH_CACHE")
    m.cache_format, m.filepath = "PC2", path
    m.frame_start = 1
    m.interpolation = "LINEAR"
    paths.append(path)
    return ob




class Half:
    """The cloth with half as many squares each way, which hangs several times faster and in folds as wide as those of a stout cloth. back() gives every point again."""

    def __init__(self, d):
        self.grids = [(d[k], k[3:] in ("low", "hips") or k.startswith(("id_sleeve", "id_leg"))) for k in d.files if k.startswith("id_")]      # a grid, and does it close into a ring
        self.n = len(d["V"])
        known = {frozenset(int(i) for i in f): [int(i) for i in f] for f in d["F"]}
        F = []
        for g, ring in self.grids:
            g_ = np.c_[g, g[:, :1]] if ring else g
            for i in range(0, g.shape[0] - 1, 2):
                for j in range(0, g_.shape[1] - 1, 2):
                    f = [int(x) for x in (g_[i, j], g_[i, j + 2], g_[i + 2, j + 2], g_[i + 2, j])]
                    small = known.get(frozenset(int(x) for x in g_[i:i + 2, j:j + 2].ravel()))
                    if small is None or len(set(f)) < 4:
                        continue
                    a = small.index(int(g_[i, j]))
                    F.append(f if small[(a + 1) % 4] == int(g_[i, j + 1]) else f[::-1])
        self.keep, F = np.unique(np.array(F), return_inverse=True)
        self.F = F.reshape(-1, 4)
        self.at = np.full(self.n, -1)
        self.at[self.keep] = np.arange(len(self.keep))

    def back(self, move):
        """From what the kept points do to what all points do: smooth curves along both ways of each grid."""
        out, times = np.zeros((self.n, 3)), np.zeros(self.n)

        def between(a, ring):                    # Catmull-Rom halfway points along the first axis
            p = np.concatenate([a[-1:], a, a[:2]]) if ring else np.concatenate([2 * a[:1] - a[1:2], a, 2 * a[-1:] - a[-2:-1]])
            mid = (-p[:-3] + 9 * p[1:-2] + 9 * p[2:-1] - p[3:]) / 16
            full = np.zeros((len(a) + len(mid), *a.shape[1:]))
            full[::2], full[1::2] = a, mid
            return full
        for g, ring in self.grids:
            c = move[self.at[g[::2, ::2]]]
            v = between(between(c, False).transpose(1, 0, 2), ring).transpose(1, 0, 2)
            out += np.stack([np.bincount(g.ravel(), v[..., k].ravel(), self.n) for k in range(3)], 1)
            times += np.bincount(g.ravel(), minlength=self.n)
        out /= np.maximum(times, 1)[:, None]
        out[self.keep] = move
        return out


paths = []
for n in [k for k in plan.files if k.startswith("solid_")]:
    n = n[6:]
    ob = moving(n, plan["solid_" + n], plan["faces_" + n])
    ob.modifiers.new("c", "COLLISION")
    ob.collision.thickness_outer, ob.collision.thickness_inner = (.0025 if n == "body" else .003), .03
    ob.collision.cloth_friction, ob.collision.damping = 14, .3
    ob.collision.use_normal = False
half = Half(cutd) if OPT.get("half", "1") == "1" else None
whole = plan["cloth"]
keep = half.keep if half else np.arange(whole.shape[1])
frames = whole[:, keep]
ob = moving("cloth", frames, half.F if half else cutd["F"])
me = ob.data
for name in ("pin", "loose"):
    g = ob.vertex_groups.new(name=name)
    a = plan[name][keep]
    for i in np.flatnonzero(a > .003):
        g.add([int(i)], float(min(1, a[i])), "REPLACE")
m = ob.modifiers.new("cloth", "CLOTH")
s = m.settings
s.quality, s.mass, s.air_damping = int(OPT.get("quality", 7)), .32, 2
s.compression_stiffness = float(OPT.get("squeeze", 30))
s.tension_stiffness = float(OPT.get("stretch", 8))                 # gives way where skinning stretches the body more than a real one, so that the body stays inside
s.shear_stiffness = float(OPT.get("shear", 15))
s.bending_stiffness = float(OPT.get("bend", 25))
s.tension_damping = s.compression_damping = s.shear_damping = 9
s.bending_damping = 2.0
s.vertex_group_mass, s.pin_stiffness = "pin", 1
s.vertex_group_shrink, s.shrink_min, s.shrink_max = "loose", 0.0, -float(OPT.get("loose", .02))
c = m.collision_settings
c.collision_quality, c.distance_min = 3, .002
c.use_self_collision = OPT.get("self", "1") == "1"
c.self_distance_min, c.self_friction = .002, 5
n = len(frames)
m.point_cache.frame_start, m.point_cache.frame_end = 1, n
sc.frame_start, sc.frame_end = 1, n
marks = {int(f): str(k) for k, f in zip(plan["mark_names"], plan["mark_frames"])}
out, begun = {}, time.time()
for f in range(1, n + 1):
    sc.frame_set(f)
    if f in marks or f % 20 == 0:
        ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        v = np.empty(len(ev.vertices) * 3)
        ev.vertices.foreach_get("co", v)
        v = v.reshape(-1, 3)
        print(f"frame {f}/{n} {time.time() - begun:.0f} s, off its path by {np.linalg.norm(v - frames[f - 1], axis=1).mean():.4f}, most {np.linalg.norm(v - frames[f - 1], axis=1).max():.3f}", marks.get(f, ""), flush=True)
        if f in marks:
            out[marks[f]] = whole[f - 1] + half.back(v - frames[f - 1]) if half else v
            np.savez(os.path.join(FOLDER, PIECE + "_hung.npz"), **out)
for p in paths:
    os.remove(p)
print("DRAPED", PIECE, list(out))
