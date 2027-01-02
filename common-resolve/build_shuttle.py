"""Builds the Good Errand, the shuttle of the Common Resolve: two pilots, six seats or two stretchers, 11 m long. It goes where people are in trouble.

    python tools/run_blender.py common-resolve/build_shuttle.py [out=<folder>]

Writes good_errand.glb. build_shuttle_sections.py makes the breakaway sections from the same parts, build_shuttle_shield.py the shield around it.

Meters, bow -Y, port +X, up +Z; the origin is where Dock_01_Rest and Dock_02_Rest of the ship expect it.
The head is round, because people live there; behind it the body is angular, because it works. A spine rises from the head and carries the coils. A ramp at the stern and the docking
collar in the nose lead to one straight aisle. The room behind the ramp is the airlock, so the cabin keeps its air while the ramp is down.
Everything outside lies on one surface, hull(y, where round the section), and is cut from it: plates, windows, petals, pockets, wells. So nothing can drift apart.
"""
import json
import math
import os
import random
import subprocess
import sys
import tempfile

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE = os.environ.get("SHUTTLE_HOME") or os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]
import interior_kit as kit  # noqa: E402
import duty_kit  # noqa: E402
import glass  # noqa: E402
import layers  # noqa: E402
import materials  # noqa: E402
import room_lamps  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = next((a[4:] for a in ARGS if a.startswith("out=")), HERE)
V, rad, X, Y, Z = Vector, math.radians, Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
T3 = lambda x=0, y=0, z=0: Matrix.Translation((x, y, z))     # noqa: E731
turn = lambda a, axis: Matrix.Rotation(rad(a), 4, axis)     # noqa: E731

kit.start()
layers.begin(20, stop=False)
for key_, name_, set_, color_, rough_, metal_, relief_ in (("HULL", "Hull pale", "painted", (.58, .59, .59), .46, 0, 1), ("HULL2", "Hull pearl", "painted", (.48, .50, .52), .44, 0, 1), ("GREY_", "Hull shade", "painted", (.23, .25, .28), .46, 0, 1),
                                                          ("NAVY", "Hull blue", "painted", (.016, .045, .125), .40, 0, 1), ("STEEL", "Gunmetal", "brushed", (.155, .165, .18), .40, .9, 1), ("COPPER", "Coil copper", "brushed", (.52, .25, .10), .34, 1, 1),
                                                          ("MATT", "Matt black", "composite", (.014, .016, .019), .85, 0, 1)):
    m_ = kit.material(name_, color_, metal_, rough_)
    materials.dress(m_, set_, color_, rough_, metal_, relief_)
    globals()[key_] = kit.add(m_)
for key_, name_, color_, rough_, glow_, alpha_ in (("CLEAR", "Window glass", (.02, .03, .04), .05, 0, .14), ("ENGINE", "Engine light", (.10, .30, 1), .5, 3.2, 1), ("PORT_", "Port light", (1, .02, .01), .5, 6, 1), ("STAR_", "Starboard light", (.01, 1, .12), .5, 6, 1),
                                                   ("WHITE_", "Stern light", (1, 1, 1), .5, 6, 1), ("AIR", "Status air", (.05, 1, .25), .5, 3, 1), ("VACUUM", "Status vacuum", (1, .05, .03), .5, 3, 1), ("COILLIGHT", "Coil light", (.05, .20, 1), .5, 3, 1),
                                                   ("LANDING", "Landing light", (1, .95, .86), .5, 5, 1), ("SHIELDNODE", "Shield emitter", (.015, .085, 1), .5, 2, 1)):
    globals()[key_] = kit.add(kit.material(name_, color_, 0, rough_, glow_, alpha_))
PALE, PEARL, SHADE, DARK, BRONZE, EDGE, RED = kit.PALE, kit.PEARL, kit.SHADE, kit.DARK, kit.BRONZE, kit.EDGE, kit.RED
root = kit.new_root("GoodErrand")
box, rod, loft, sweep, revolve, finish, pivot, clip, soften, empty = kit.box, kit.tube, kit.loft, kit.sweep, kit.revolve, kit.finish, kit.pivot, kit.clip, kit.soften, kit.empty
bm_ = bmesh.new


def move(name, ob, frames, **ways):
    """One clip for several properties of one object, which a file needs in a single track. ways: property = its values at the frames."""
    ob.animation_data_create()
    act = bpy.data.actions.new(f"{name}_{ob.name}")
    ob.animation_data.action = act
    for prop, values in ways.items():
        for f, v in zip(frames, values):
            setattr(ob, prop, v)
            ob.keyframe_insert(prop, frame=f)
    slot = ob.animation_data.action_slot
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    track = ob.animation_data.nla_tracks.new()
    track.name = name
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    track.mute = True
    ob.animation_data.action = None
    for prop, values in ways.items():
        setattr(ob, prop, values[0])
        kit.CLIPS.setdefault(name, []).append((ob, prop, list(zip(frames, values))))


def revolve(bm, profile, mats, *a, **kw):
    """kit.revolve, where the last material goes on to the end of the profile."""
    kit.revolve(bm, profile, mats + mats[-1:] * (len(profile) - len(mats)) if isinstance(mats, list) else mats, *a, **kw)

# ================================================================ the form
F, G, CZ = -1.10, -2.55, -.75                    # the cabin's floor, the ground under the feet, the middle of the collar
EYE = V((1.28, -3.75, .52))                      # the port pilot's eyes
NOSE, TAIL = -5.72, 3.5
# the hull by its edges: y, then x and z of the belly's edge, the chine, the shoulder, the foot of the spine and the edge of its back; last, how round these are
FORM = [(-5.72, .58, -2.02, 1.30, -1.30, 1.30, -.20, .96, .30, .50, .55, 1), (-5.4, .8, -1.96, 1.78, -1.28, 1.76, -.05, 1.28, .62, .66, .90, 1), (-4.8, 1.05, -1.78, 2.06, -1.2, 2.02, .12, 1.5, .96, .8, 1.25, 1),
        (-3.8, 1.3, -1.62, 2.2, -1.12, 2.1, .35, 1.58, 1.25, .8, 1.54, .9), (-3.0, 1.42, -1.6, 2.18, -1.1, 2.02, .5, 1.5, 1.28, .74, 1.66, .6), (-2.4, 1.45, -1.6, 2.14, -1.1, 1.94, .72, 1.6, 1.18, .95, 1.68, .2),
        (-1.2, 1.48, -1.6, 2.16, -1.08, 1.90, .84, 1.4, 1.2, .82, 1.82, .1), (1.0, 1.48, -1.6, 2.14, -1.08, 1.80, .86, .94, 1.2, .44, 2.26, .08), (3.5, 1.45, -1.5, 2.0, -1.05, 1.62, .86, .86, 1.2, .40, 2.5, .08)]
NS, NC = 5, 6                                    # steps along each side of the section, and round each of its edges


def at(y):
    k = max(0, min(len(FORM) - 2, sum(s[0] <= y for s in FORM) - 1))
    p = [FORM[max(k - 1, 0)], FORM[k], FORM[k + 1], FORM[min(k + 2, len(FORM) - 1)]]
    d, out = p[2][0] - p[1][0], []
    u = (y - p[1][0]) / d
    for c in range(1, 12):
        s, a, b = (p[2][c] - p[1][c]) / d, (p[2][c] - p[0][c]) / (p[2][0] - p[0][0]), (p[3][c] - p[1][c]) / (p[3][0] - p[1][0])
        a, b = (0 if q * s <= 0 else math.copysign(min(abs(q), 3 * abs(s)), q) for q in (a, b))
        out.append((2 * u ** 3 - 3 * u * u + 1) * p[1][c] + (u ** 3 - 2 * u * u + u) * d * a + (3 * u * u - 2 * u ** 3) * p[2][c] + (u ** 3 - u * u) * d * b)
    return out


FLANK = (.20, .17, (-2.9, -1.6, .0, 3.3))        # how far the sides swell round the folded petals: at the chine, more in the middle; and from where to where


def swell(y):
    a, b, c, d = FLANK[2]
    return kit.ease(a, b, y) * (1 - kit.ease(c, d, y))


def chine(y):
    """How far to port the hull's lower hard edge lies at y."""
    return at(y)[2] + FLANK[0] * swell(y)


def section(y):
    """Half of the hull's outline at y, from the keel to the top of the back."""
    q = at(y)
    P = [V((0, q[1]))] + [V((q[2 * i], q[2 * i + 1])) for i in range(5)] + [V((0, q[9]))]
    half = [(P[i + 1] - P[i]).length / 2 for i in range(6)]
    out, last = [], P[0]
    for i in range(1, 6):
        t = q[10] * .96 * min(half[i - 1] * (2 if i == 1 else 1), half[i] * (2 if i == 5 else 1)) + .025
        a, c, b = P[i] + (P[i - 1] - P[i]).normalized() * t, P[i], P[i] + (P[i + 1] - P[i]).normalized() * t
        out += [last.lerp(a, k / NS) for k in range(NS)] + [a * (1 - u) ** 2 + c * 2 * u * (1 - u) + b * u * u for u in (k / NC for k in range(NC))]
        last = b
    w = swell(y)
    for p in out if w else []:                   # the flank, by how far up it a point lies
        lo, mid, hi = P[1].y, P[2].y, P[3].y
        u = (hi - p.y) / (hi - mid)
        p.x += w * (FLANK[0] * u + FLANK[1] * 4 * u * (1 - u) if 0 < u <= 1 else FLANK[0] * max(0, (p.y - lo) / (mid - lo)) if u > 1 else 0)
    return [V((p.x, y, p.y)) for p in out + [last.lerp(P[6], k / NS) for k in range(NS + 1)]]


def band_of(j):
    """Which plate strand a step of the section belongs to: belly, chine, side, shoulder, flank of the spine, back. Each strand begins with the edge below it."""
    return 0 if j < NS else min(5, 1 + (j - NS) // (NS + NC))


def skin(y0=NOSE, y1=TAIL):
    """The port half as one sheet. Layer `out`: the way out of the hull at each corner. Layer `band`: the strand of each face."""
    bm = bm_()
    L, B = bm.verts.layers.float_vector.new("out"), bm.faces.layers.int.new("band")
    y_ = min(max(-3.0, y0), y1)                  # the round head has finer steps than the body
    ys = (list(np.linspace(y0, y_, round((y_ - y0) / .075) + 1)) if y_ > y0 else [y0]) + (list(np.linspace(y_, y1, round((y1 - y_) / .13) + 1))[1:] if y1 > y_ else [])
    R = [section(y) for y in ys]
    n, k, rows = len(R[0]), len(R) - 1, []
    for i in range(k + 1):
        row = []
        for j in range(n):
            v = bm.verts.new(R[i][j])
            o = (R[min(i + 1, k)][j] - R[max(i - 1, 0)][j]).cross(R[i][min(j + 1, n - 1)] - R[i][max(j - 1, 0)]).normalized()
            if j in (0, n - 1):
                o.x = 0
            v[L] = o.normalized()
            row.append(v)
        rows.append(row)
    for p, q in zip(rows, rows[1:]):
        for j in range(n - 1):
            f = bm.faces.new((p[j], q[j], q[j + 1], p[j + 1]))
            f[B] = band_of(j)
    return bm


def cut(bm, planes, only=None):
    """Draws lines into the sheet where the planes meet it. only: a test for the faces that are cut."""
    for co, no in planes:
        faces = [f for f in bm.faces if only is None or only(f)]
        bmesh.ops.bisect_plane(bm, geom=list({v for f in faces for v in f.verts}) + list({e for f in faces for e in f.edges}) + faces, dist=1e-4, plane_co=co, plane_no=no)


def keep(bm, test):
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not test(f.calc_center_median())], context="FACES")


def out_of(bm):
    L = bm.verts.layers.float_vector["out"]
    out = {v: v[L].normalized() for v in bm.verts}
    return {v: -n if n.x * v.co.x + n.z * v.co.z < 0 else n for v, n in out.items()}             # a cut close beside an edge can turn it round


def shell(bm, lo, hi, mat=None, rim=lambda c: True):
    """Turns the sheet into a solid between two distances from the hull. rim: whether an edge with its middle at c gets a side; what lies inside another part needs none."""
    N, vs, fs = out_of(bm), bm.verts[:], bm.faces[:]
    es = [e for e in bm.edges if len(e.link_faces) == 1 and max(abs(v.co.x) for v in e.verts) > 1e-5 and rim((e.verts[0].co + e.verts[1].co) / 2)]
    new = {v: bm.verts.new(v.co + N[v] * hi) for v in vs}
    for v in vs:
        v.co = v.co + N[v] * lo
    for f in fs:
        f.material_index = f.material_index if mat is None else mat
        bm.faces.new([new[v] for v in f.verts]).material_index = f.material_index
        f.normal_flip()
    for e in es:
        f = e.link_faces[0]
        bm.faces.new([e.verts[0], e.verts[1], new[e.verts[1]], new[e.verts[0]]]).material_index = f.material_index
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def mirrored(bm):
    """The same on the starboard side, in one mesh."""
    other = bm.copy()
    other.transform(Matrix.Scale(-1, 4, X))
    bmesh.ops.reverse_faces(other, faces=other.faces[:])
    me = bpy.data.meshes.new("tmp")
    other.to_mesh(me)
    other.free()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    return bm


def rimmed(bm, gap, edge, up, deep):
    """Draws the rim of a sheet in by gap + edge, and builds the bevel and the side round it. Corners that would fold over join the rim or move along with it."""
    border = lambda: [e for e in bm.edges if len(e.link_faces) == 1]     # noqa: E731
    on = {v for e in border() for v in e.verts}
    weld, far = {}, .016
    from mathutils.kdtree import KDTree
    kd, rim_list = KDTree(len(on)), list(on)
    for i, v in enumerate(rim_list):
        kd.insert(v.co, i)
    kd.balance()
    for v in bm.verts:
        if v not in on:
            _, i, d = kd.find(v.co)
            if d < far:
                weld[v] = rim_list[i]
    taken = set()

    def sharp(v):                                # real corners stay, and the points between them go
        a, b = [e.other_vert(v).co - v.co for e in v.link_edges if len(e.link_faces) == 1][:2]
        return -a.angle(b, 0) if a.length * b.length else 0
    for v in sorted(rim_list, key=sharp, reverse=True):                           # crowded corners on the rim itself
        if v in taken:
            continue
        for _, i, d in kd.find_range(v.co, .009):
            w = rim_list[i]
            if w is not v and w not in taken and any(e.other_vert(v) is w for e in v.link_edges):
                weld[w] = v
                taken.add(w)
        taken.add(v)
    weld = {a: b for a, b in weld.items() if b not in weld}
    bmesh.ops.weld_verts(bm, targetmap=weld)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges)
    bm.normal_update()
    B = border()
    N, way = {v: v.normal.copy() for v in bm.verts}, {}
    for e in B:
        l = e.link_loops[0]
        a, b = l.vert, l.link_loop_next.vert
        d = (b.co - a.co).normalized()
        inward = l.face.normal.cross(d).normalized()
        for v in (a, b):
            way.setdefault(v, []).append(inward)
    move = {}
    for v, ws in way.items():
        m = sum(ws, V())
        m = m.normalized() if m.length > 1e-3 else ws[0]
        move[v] = m / max(.5, min(m.dot(w) for w in ws))
    w_ = gap + edge
    ends = [(e.verts[0].co.copy(), e.verts[1].co.copy(), e.verts[0], e.verts[1]) for e in B]
    kd = KDTree(len(ends))
    for i, (a, b, _, _) in enumerate(ends):
        kd.insert((a + b) / 2, i)
    kd.balance()
    for v in [v for v in bm.verts if v not in move]:
        best = None
        for _, i, _ in kd.find_n(v.co, 4):
            a, b, va, vb = ends[i]
            u = max(0, min(1, (v.co - a).dot(b - a) / max((b - a).length_squared, 1e-12)))
            d = (a.lerp(b, u) - v.co).length
            if best is None or d < best[0]:
                best = d, (move[va] * (1 - u) + move[vb] * u)
        if best and best[0] < 3 * w_:
            v.co += best[1] * w_ * (1 - best[0] / (3 * w_)) + N[v] * up
        else:
            v.co += N[v] * up
    mid, low = {}, {}
    for v, m in move.items():
        mid[v], low[v] = bm.verts.new(v.co + m * gap), bm.verts.new(v.co + m * gap - N[v] * deep)
        v.co += m * w_ + N[v] * up
    for e in B:
        l = e.link_loops[0]
        a, b = l.vert, l.link_loop_next.vert
        bm.faces.new((b, a, mid[a], mid[b]))
        bm.faces.new((mid[b], mid[a], low[a], low[b]))


def sheet_plates(bm, groups, mats, gap=.006, edge=.009, up=.005, deep=.035):
    """Plates from the sheet: every group of faces becomes one, with a joint round it, a beveled edge and sides that go down to the dark layer below. groups: {name: faces}."""
    out = bm_()
    lay = None
    for name, faces in groups.items():
        part = bm.copy()
        part.faces.ensure_lookup_table()
        ids = {f.index for f in faces}
        bmesh.ops.delete(part, geom=[f for f in part.faces if f.index not in ids], context="FACES")
        rimmed(part, gap, edge, up, deep)
        for f in part.faces:
            f.material_index = mats(name) if callable(mats) else mats
        me = bpy.data.meshes.new("tmp")
        part.to_mesh(me)
        part.free()
        out.from_mesh(me)
        bpy.data.meshes.remove(me)
    return out


def tree_of(*obs):
    """For rays and distances: meshes of Blender objects or sheets, where they stand."""
    vs, fs = [], []
    for o in obs:
        n = len(vs)
        if isinstance(o, bmesh.types.BMesh):
            o.verts.index_update()
            vs += [v.co.copy() for v in o.verts]
            fs += [[n + v.index for v in f.verts] for f in o.faces]
        else:
            M = layers.world(o)
            vs += [M @ v.co for v in o.data.vertices]
            fs += [[n + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(vs, fs)


# ================================================================ where the glass is
phi = lambda c: math.degrees(math.atan2(c.z - CZ, abs(c.x)))     # noqa: E731   the angle round the collar, from port
Y0, YT, YS, UP = -5.60, -4.35, -3.02, .86        # glass begins behind the collar's frame; the front panes end at YT, the side panes at YS and UP
LOW = ((0, -3.02, -.36), (0, -.27, 1))           # the sill falls from the pilot's knee towards the nose
low = lambda y: -.36 + (y + 3.02) * .27     # noqa: E731
POST, MID = (57.2, 59.8), (-4.265, -4.225)
ray = lambda a: ((0, 0, CZ), (-math.sin(rad(a)), 0, math.cos(rad(a))))     # noqa: E731   the plane through the collar's axis at that angle


def is_glass(c):
    return phi(c) > POST[1] and Y0 < c.y < YT or phi(c) < POST[0] and Y0 < c.y < YS and low(c.y) < c.z < UP and not MID[0] < c.y < MID[1]


def is_frame(c):
    return not is_glass(c) and (c.y < Y0 or c.y < YT and POST[0] - .01 < phi(c) < POST[1] + .01 or Y0 < c.y < YS and phi(c) < POST[0] and low(c.y) < c.z < UP)


PANES = [((0, y, 0), (0, 1, 0)) for y in (Y0, YT, YS, *MID)] + [LOW, ((0, 0, UP), (0, 0, 1)), ray(POST[0]), ray(POST[1])]
SLANT = ((0, 2.95, -1.6), (0, 1, .30))           # the stern leans like the folded ramp
stern = lambda z: 2.95 - (z + 1.6) * .30     # noqa: E731
UNDER = 1.24                                     # the underside of the tail
WELLS = [(-3.32, -1.68), (.78, 2.42)]
WELL = ((0, 0, -1.14), (0, 0, 1)), ((1.36, 0, 0), (1, 0, 0))
behind = lambda c: (c - V(SLANT[0])).dot(V(SLANT[1])) > 0 and c.z < UNDER     # noqa: E731
in_well = lambda c: any(a < c.y < b for a, b in WELLS) and c.z < -1.14 and abs(c.x) > 1.36     # noqa: E731
# the engines grow out of the shoulders: middle of each section, and half its width
ENGINE_PATH = [((1.22, -1.0, 1.08), .06), ((1.30, -.3, 1.22), .20), ((1.38, .5, 1.35), .34), ((1.44, 1.3, 1.41), .42), ((1.45, 2.9, 1.42), .42), ((1.45, 3.1, 1.42), .38)]


def engine_ring(y, grow=0.0, n=40):
    k = max(0, min(len(ENGINE_PATH) - 2, sum(c[0][1] <= y for c in ENGINE_PATH) - 1))
    (a, r0), (b, r1) = ENGINE_PATH[k], ENGINE_PATH[k + 1]
    u = (y - a[1]) / (b[1] - a[1])
    c, r = V(a).lerp(V(b), u), r0 + (r1 - r0) * u + grow
    sq = lambda q: math.copysign(abs(q) ** .45, q)     # noqa: E731
    return [V((c.x + r * sq(math.cos(t)), y, c.z + r * sq(math.sin(t)))) for t in ((j + .5) * math.tau / n for j in range(n))]


# ================================================================ the petals, and where they lie when they are folded
PETALS = {
    "Side": dict(hub=.20, under=.175, wide={0: .20, 2: .16, 4: .18}, planes=[((0, Y0 - .02, 0), (0, 1, 0)), ((0, -2.92, 0), (0, 1, 0)), ((0, 0, .95), (0, 0, 1)), ((0, -3.02, -.45), (0, -.27, 1)), ray(58.35)], tip=-5.0, seams=(-3.85,),
                 inside=lambda c, g=0: c.y > Y0 - .02 - g and c.y < -2.92 + g and phi(c) < 58.35 + 40 * g and low(c.y) - .09 - g < c.z < .95 + g,
                 pivot=V((2.1, -4.2, 0)), start=(2.10, -.80, -.17, 0, rad(-9), rad(15)), deep=lambda y: .34 if y < -.9 else .17),
    "Top": dict(hub=.16, under=.095, wide={}, planes=[((0, Y0 - .02, 0), (0, 1, 0)), ((0, -4.25, 0), (0, 1, 0)), ((.012, 0, 0), (1, 0, 0)), ray(58.65)], tip=-5.12, seams=(),
                inside=lambda c, g=0: c.y > Y0 - .02 - g and c.y < -4.25 + g and phi(c) > 58.65 - 40 * g and c.x > .012 - g,
                pivot=V((.5, -4.85, 1.1)), start=(.72, -1.95, 1.62, rad(-28), rad(10), 0), deep=lambda y: .13)}
place = lambda q: T3(*q[:3]) @ turn(math.degrees(q[5]), "Z") @ turn(math.degrees(q[4]), "Y") @ turn(math.degrees(q[3]), "X")     # noqa: E731


def petal_sheet(p, lo=.05, hi=.13):
    bm = skin(NOSE, -2.6)
    cut(bm, p["planes"] + [((0, y, 0), (0, 1, 0)) for y in (p["tip"], *p["seams"])])
    keep(bm, p["inside"])
    return bm


def settle(name, p):
    """Finds the place beside the body where a folded petal lies flush: its outside level with the hull, its inside no deeper than its pocket may be."""
    bm = petal_sheet(p)
    N, O = out_of(bm), T3(*-p["pivot"])
    pts = [(O @ (v.co + N[v] * .05), O @ (v.co + N[v] * .13)) for v in bm.verts][::4]
    bm.free()
    body, rnd = tree_of(skin()), random.Random(4)
    engine = BVHTree.FromPolygons([q for y in np.linspace(-1.0, 2, 20) for q in engine_ring(y)], [[i * 40 + j, i * 40 + (j + 1) % 40, (i + 1) * 40 + (j + 1) % 40, (i + 1) * 40 + j] for i in range(19) for j in range(40)])

    def high(q, tree):
        a, n, _, d = tree.find_nearest(q)
        return (q - a).dot(n) if d > 1e-6 else 0

    def cost(x):
        m, c = place(x), 0
        for lo, hi in pts:
            a, b = m @ lo, m @ hi
            c += high(b, body) ** 2 + 30 * max(0, -p["deep"](a.y) + .035 - high(a, body))
            if name == "Side":
                c += 8 * max(0, b.z - .78) + 8 * max(0, -1.22 - b.z) + 6 * max(0, b.y - .95) + 6 * max(0, -2.50 - b.y)
                e, n, _, d = engine.find_nearest(a)
                c += 20 * max(0, .05 - d)
            else:
                c += 8 * max(0, .03 - a.x) + 4 * max(0, -2.9 - b.y) + 4 * max(0, b.x - 1.55)
        s, h = m.to_3x3() @ Y, m.to_3x3() @ Z
        return c / len(pts) + (.06 * s.z ** 2 + .05 * h.y ** 2 if name == "Side" else 0) + .6 * s.x ** 2 * (name == "Top")
    best, w, x = cost(p["start"]), .15, list(p["start"])
    for _ in range(1100):
        y = [a + rnd.gauss(0, w) * (1 if i < 3 else .6) for i, a in enumerate(x)]
        c = cost(y)
        if c < best:
            best, x = c, y
        else:
            w = max(.003, w * .993)
    print("SETTLED", name, round(best, 4), [round(a, 3) for a in x], flush=True)
    return x


FOLD = os.path.join(tempfile.gettempdir(), "good_errand_petals.json")          # found once, and again when the form changes
stamp = repr((FORM, FLANK, ENGINE_PATH, [(str(p["planes"]), p["start"], [p["deep"](y) for y in (-2, -1.2, 0)]) for p in PETALS.values()], 9))
try:
    found = json.load(open(FOLD))
    assert found["stamp"] == stamp
except Exception:
    found = dict(stamp=stamp, **{k: settle(k, p) for k, p in PETALS.items()})
    json.dump(found, open(FOLD, "w"))
for k_, p_ in PETALS.items():
    p_["rest"] = place(found[k_])
    p_["back"] = T3(*p_["pivot"]) @ p_["rest"].inverted()                        # from the folded place to the closed one

# ================================================================ the hull with its pockets
def folded(p, g):
    """The planes round a folded petal, g wider, and whether a point lies between them."""
    M, mid = p["back"].inverted(), V((0, 0, 0))
    bm = petal_sheet(p)
    N = out_of(bm)
    for v in bm.verts:
        v.co = M @ (v.co + N[v] * .05)
    mid = sum((v.co for v in bm.verts), V()) / len(bm.verts)
    bm.normal_update()
    R, out = M.to_3x3(), []
    for i, (co, no) in enumerate(p["planes"]):
        co, no = M @ V(co), (R @ V(no)).normalized()
        s = math.copysign(1, (mid - co).dot(no))
        out.append((co - no * s * p["wide"].get(i, g if i else .13), no * s))
    tree = tree_of(bm)
    bm.free()
    return out, tree, mid


def sheet_point(p, y, pick_, d):
    """A point of a closed petal, d off the hull: pick_ chooses among the corners near y."""
    bm = petal_sheet(p)
    N = out_of(bm)
    v = min(bm.verts, key=lambda v: 3 * abs(v.co.y - y) + pick_(v.co))
    q, n = v.co + N[v] * d, N[v]
    bm.free()
    return q, n


REACH_ = {}                                      # the arms: each swings in one plane, round a hub that lies level with the hull, so that the arm needs only a shallow trench
for name, p in PETALS.items():
    wrist, _ = sheet_point(p, -3.05 if name == "Side" else -4.36, (lambda c: abs(c.z - .05)) if name == "Side" else (lambda c: abs(c.x - .62)), .03)
    M0 = p["back"].inverted()                    # closed to folded
    a, c = M0 @ wrist, wrist                     # where the wrist is when folded, and when closed
    mid, chord = (a + c) / 2, (c - a)
    way = V((1, 0, .10)) if name == "Side" else V((.25, 0, 1))
    way = (way - chord * way.dot(chord) / chord.length_squared).normalized()
    hub, axis = mid + way * p["hub"], chord.normalized().cross(way)
    e_ = chord.normalized()
    t0, t1 = (math.atan2((q - hub).dot(way), (q - hub).dot(e_)) for q in (a, c))
    t0 += math.tau if t0 < 0 else 0              # round by the outside
    REACH_[name] = dict(hub=hub, axis=axis, L=(a - hub).length, t0=t0, t1=t1, e=(e_, way), wrist=wrist, folded=a, M0=M0)
    print("ARM", name, "length", round((a - hub).length, 2), "turns", round(math.degrees(t0 - t1)), "hub", [round(q, 2) for q in hub])


def trench(bm, d, end):
    """Where an arm lies, towards the window or towards its folded petal, sunk into the hull so that the arm passes."""
    hub, A, W = d["hub"], d["axis"], d["e"][1]
    to = (d[end] - hub).normalized()
    up = A.cross(to)
    up = up if up.dot(W) > 0 else -up
    L = d["L"]
    planes = [(hub - A * .275, A), (hub + A * .275, -A), (hub + to * (-.14 if end == "wrist" else .14), to), (hub + to * (L + (.5 if end == "wrist" else .1)), -to)]
    near = lambda f: abs((outer(f) - hub).dot(up)) < .6 and -.3 < (outer(f) - hub).dot(to) < L + .1     # noqa: E731
    cut(bm, planes, near)
    T, N, zone, band = bm.verts.layers.float_vector["out"], out_of(bm), bm.faces.layers.int["zone"], bm.faces.layers.int["band"]
    R = [f for f in bm.faces if near(f) and all((outer(f) - co).dot(no) > 0 for co, no in planes) and not is_glass(outer(f)) and not is_frame(outer(f))]
    R = [f for f in R if min((v.co - hub).dot(up) / max(.2, N[v].dot(up)) for v in f.verts) > -.13]
    new, inside, most = {}, set(R), 0
    for v in {v for f in R for v in f.verts}:
        x = max(0, (v.co - hub).dot(to))
        s = min(-.015, (-.062 + .012 * x / L - (v.co - hub).dot(up)) / max(.4, N[v].dot(up)))
        most = min(most, s)
        new[v] = bm.verts.new(v.co + N[v] * s)
        new[v][T] = v[T]
        new[v][bm.verts.layers.float["deep"]] = -s
    rim = [(e, next(f for f in e.link_faces if f in inside)) for e in {e for f in R for e in f.edges} if sum(f in inside for f in e.link_faces) == 1 and len(e.link_faces) == 2]
    for f in R:
        g = bm.faces.new([new[v] for v in f.verts])
        g[zone], g[band] = 1, f[band]
    for e, f in rim:
        loop = next(l for l in e.link_loops if l.face is f)
        a, b = loop.vert, loop.link_loop_next.vert
        g = bm.faces.new((a, b, new[b], new[a]))
        g[zone] = 2
    print("TRENCH", len(R), "faces, deepest", round(most, 3), flush=True)
    bmesh.ops.delete(bm, geom=R, context="FACES")


outer = lambda f: f.calc_center_median()     # noqa: E731


def hull():
    """The port half with a pocket for each petal. Layer `zone`: 1 is the floor of a pocket, 2 its wall."""
    bm = skin()
    bm.faces.layers.int.new("zone")
    bm.verts.layers.float.new("deep")
    zone, deep = bm.faces.layers.int["zone"], bm.verts.layers.float["deep"]
    for d in REACH_.values():
        trench(bm, d, "folded")
        trench(bm, d, "wrist")
    for p in PETALS.values():
        planes, tree, mid = folded(p, .03)
        near = lambda f, t=tree: (t.find_nearest(f.calc_center_median(), 1.2)[0] is not None)     # noqa: E731
        cut(bm, planes, near)
        L, N, band = bm.verts.layers.float_vector["out"], out_of(bm), bm.faces.layers.int["band"]
        R = [f for f in bm.faces if near(f) and all((f.calc_center_median() - co).dot(no) > 0 for co, no in planes)]
        new, rim = {}, {}
        for v in {v for f in R for v in f.verts}:
            hit = tree.ray_cast(v.co - N[v] * .7, N[v], 1.5)
            s = (hit[3] - .7) if hit[0] is not None else None
            if s is None:
                a, _, _, _ = tree.find_nearest(v.co)
                s = (a - v.co).dot(N[v])
            s = min(-.02, s - p["under"])             # room for the arm between the two
            w = bm.verts.new(v.co + N[v] * s)
            w[deep] = -s
            w[L] = v[L]
            new[v] = w
        inside = set(R)
        rim = [(e, next(f for f in e.link_faces if f in inside)) for e in {e for f in R for e in f.edges} if sum(f in inside for f in e.link_faces) == 1 and len(e.link_faces) == 2]
        for f in R:
            g = bm.faces.new([new[v] for v in f.verts])
            g[zone], g[band] = 1, f[band]
        for e, f in rim:
            loop = next(l for l in e.link_loops if l.face is f)
            a, b = loop.vert, loop.link_loop_next.vert
            g = bm.faces.new((a, b, new[b], new[a]))
            g[zone] = 2
        bmesh.ops.delete(bm, geom=R, context="FACES")
    return bm


BASE = hull()                                    # with pockets, before any plate is cut
Z_ = BASE.faces.layers.int["zone"]

# ---------------------------------------------------------------- plates
SEAMS = {0: (-4.5, -3.4, -2.1, -.9, .5, 1.7, 2.6), 1: (-4.6, -3.32, -1.68, -.4, .78, 2.42), 2: (-3.35, -2.6, .55, 1.75), 3: (-3.55, -2.75, -.3, 1.2, 2.5), 4: (-3.55, -2.9, -.55, .55, 1.75, 2.75), 5: (-3.55, -2.95, -.75, .35, 1.45, 2.6)}
bm = BASE.copy()
B_ = bm.faces.layers.int["band"]
zl = bm.faces.layers.int["zone"]
cut(bm, PANES, lambda f: outer(f).y < -2.8)
cut(bm, [SLANT, ((0, 0, UNDER), (0, 0, 1))], lambda f: outer(f).y > 1.5)
for w in WELLS:
    cut(bm, [*WELL, *(((0, y, 0), (0, 1, 0)) for y in w)], lambda f, w=w: w[0] - .3 < outer(f).y < w[1] + .3 and outer(f).z < -.9)
for b_, ys_ in SEAMS.items():
    cut(bm, [((0, y, 0), (0, 1, 0)) for y in ys_], lambda f, b_=b_: f[B_] == b_ and f[zl] == 0)
keep(bm, lambda c: not is_glass(c) and not is_frame(c) and not behind(c) and not in_well(c))
groups = {}
for f in bm.faces:
    f.index
bm.faces.index_update()
for f in bm.faces:
    c, b_ = outer(f), f[B_]
    key = ("pocket", f[zl]) if f[zl] else (b_, sum(c.y > y for y in SEAMS[b_]))
    groups.setdefault(key, []).append(f)
pick = random.Random(7)
TONE = {k: pick.choice((HULL, HULL, HULL2)) for k in sorted(k for k in groups if k[0] != "pocket")}      # noqa: F821
paint_of = lambda k: GREY_ if k[0] in ("pocket", 0) else TONE[k]     # noqa: E731,F821
finish(mirrored(sheet_plates(bm, groups, paint_of)), "Hull", recalc=False, sharp=28)
under = bm_()                                    # the dark layer that shows in the joints
me_ = bpy.data.meshes.new("tmp")
bm.to_mesh(me_)
under.from_mesh(me_)
N_ = {v: v.normal.copy() for v in under.verts}
under.normal_update()
for v in under.verts:
    v.co -= v.normal * .030
for f in under.faces:
    f.material_index = DARK
finish(mirrored(under), "HullUnder", recalc=False)
bm.free()

# ---------------------------------------------------------------- glass, and the frame that runs from the collar over into the window posts
bm = skin(NOSE, -2.9)
cut(bm, PANES)
g_ = bm.copy()
keep(g_, is_glass)
finish(mirrored(shell(g_, -.052, -.040, CLEAR, rim=lambda c: False)), "Windows", recalc=False)        # noqa: F821
keep(bm, is_frame)
post = lambda c: c.y > Y0 + .001     # noqa: E731
p_ = bm.copy()
keep(p_, post)
finish(mirrored(shell(p_, -.061, .014, MATT)), "WindowPosts", recalc=False)      # noqa: F821
keep(bm, lambda c: not post(c))
bm = shell(bm, -.058, .011, STEEL, rim=lambda c: c.y < Y0 - .01 or not is_frame(c + V((0, .02, 0))))               # noqa: F821
bm.normal_update()
for f in bm.faces:                               # what the pilots see of it is matt
    c = outer(f)
    if f.normal.dot(V((c.x, 0, c.z - CZ))) < 0:
        f.material_index = MATT                  # noqa: F821
finish(mirrored(bm), "NoseFrame", recalc=False)        # noqa: F821

AXIS = T3(0, 0, CZ) @ turn(90, "X")              # turned parts round the collar: their Z points to the bow
b = bm_()
revolve(b, [(.800, 5.33), (.800, 6.0), (.812, 6.024), (.836, 6.03), (1.120, 6.03), (1.158, 6.018), (1.170, 5.985), (1.170, 5.60), (1.10, 5.40), (.86, 5.33)], [PALE, BRONZE, BRONZE, STEEL, STEEL, STEEL, STEEL, STEEL, DARK, STEEL], AXIS, 96, exact=True)     # noqa: F821
for k in range(12):
    a = math.tau * (k + .5) / 12
    kit.fastener(b, AXIS @ T3(.985 * math.cos(a), .985 * math.sin(a), 6.031), .030)
revolve(b, [(.872, 6.029), (.872, 6.036), (.905, 6.036), (.905, 6.029)], DARK, AXIS, 96, closed=False, exact=True)         # the seal
for k in range(3):
    a = math.tau * (k / 3 + 1 / 12)
    sweep(b, kit.smooth([AXIS @ V((r * math.cos(a + d), r * math.sin(a + d), z)) for r, d, z in ((.80, -.16, 5.80), (.745, -.13, 5.80), (.745, .13, 5.80), (.80, .16, 5.80))], 5), .012, BRONZE, 12)
finish(b, "DockingCollar", sharp=30)
b = bm_()
revolve(b, [(1.185, 5.50), (1.185, 5.800), (1.20, 5.825), (1.235, 5.820), (1.345, 5.690), (1.372, 5.60)], STEEL, AXIS, 96, closed=False, exact=True)            # noqa: F821   the collar lies half sunk in this
for k in range(16):
    a = math.tau * (k + .5) / 16
    kit.fastener(b, AXIS @ T3(1.290 * math.cos(a), 1.290 * math.sin(a), 5.757) @ turn(math.degrees(a), "Z") @ turn(50, "Y"), .016)
finish(b, "CollarFrame", sharp=30)

# ---------------------------------------------------------------- stern and tail
bm = skin(1.8, TAIL)
cut(bm, [SLANT, ((0, 0, UNDER), (0, 0, 1))])
n_ = V(SLANT[1]).normalized()
edge_ = sorted([v.co.copy() for v in bm.verts if abs((v.co - V(SLANT[0])).dot(n_)) < 2e-4 and v.co.z < UNDER + 1e-3 and v.co.x > -1e-6], key=lambda p: math.atan2(p.z, p.x))
bm.free()
DOOR = (1.0, -1.13, .955)                        # half width, foot and head of the opening in the stern


def leaning(loops, thick, mat, up=0.0, name=None):
    """A wall in the plane of the stern between an outer loop and the loops of its openings. Points are x and z."""
    b = bm_()
    es = []
    for loop in loops:
        vs = [b.verts.new((x, stern(z), z)) for x, z in loop]
        es += [b.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
    bmesh.ops.triangle_fill(b, edges=es, use_beauty=True)
    for v in b.verts:
        v.co += n_ * up
    for f in b.faces:
        f.material_index = mat
        if f.normal.dot(n_) < 0:
            f.normal_flip()
    r = bmesh.ops.extrude_face_region(b, geom=b.faces[:])
    bmesh.ops.translate(b, verts=[v for v in r["geom"] if isinstance(v, bmesh.types.BMVert)], vec=-n_ * thick)
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    return b


def round_rect(x0, x1, z0, z1, r, n=6):
    return [(cx + r * math.cos(rad(a + 90 * k / n)), cz + r * math.sin(rad(a + 90 * k / n))) for cx, cz, a in ((x1 - r, z1 - r, 0), (x0 + r, z1 - r, 90), (x0 + r, z0 + r, 180), (x1 - r, z0 + r, 270)) for k in range(n + 1)]


rim_ = [(p.x, p.z) for p in edge_]
rim_ = rim_ + [(-x, z) for x, z in reversed(rim_) if x > 1e-4]
b = leaning([rim_, round_rect(-DOOR[0], DOOR[0], DOOR[1], DOOR[2], .07)], .16, HULL)        # noqa: F821
S_ = lambda x, z: kit.facing((x, stern(z), z), n_, up=V((0, -.30, 1)))     # noqa: E731
for s in (1, -1):                                # grips and a lamp beside the way in
    for z in (-.55, .15):
        m = S_(s * 1.30, z)
        sweep(b, kit.smooth([m @ V(q) for q in ((0, -.20, -.01), (0, -.19, .075), (0, .19, .075), (0, .20, -.01))], 5), .016, BRONZE, 14)
        for y in (-.19, .19):
            revolve(b, [(.034, -.004), (.034, .008), (.018, .012)], STEEL, m @ T3(0, y, 0), 24, closed=False)          # noqa: F821
finish(b, "Stern", sharp=30)
b = bm_()
under_ = []
for k in range(13):
    y = 2.05 + (TAIL - 2.05) * k / 12
    s = section(y)
    i = next(i for i in range(len(s)) if s[i].z >= UNDER - 1e-6 and i > 2 * NS)
    a_, c_ = s[i - 1], s[i]
    under_.append(a_.lerp(c_, (UNDER - a_.z) / max(c_.z - a_.z, 1e-6)).x if s[i].z > UNDER + 1e-5 else s[i].x)
rows = [[b.verts.new((s * x, 2.05 + (TAIL - 2.05) * k / 12, UNDER)) for s in (-1, 1)] for k, x in enumerate(under_)]
for p, q in zip(rows, rows[1:]):
    b.faces.new((p[0], p[1], q[1], q[0])).material_index = GREY_            # noqa: F821
s = [p for p in section(TAIL) if p.z >= UNDER - 1e-3]
b.faces.new([b.verts.new(p) for p in s] + [b.verts.new((-p.x, p.y, p.z)) for p in reversed(s[:-1])]).material_index = DARK
finish(b, "TailUnder")

# ---------------------------------------------------------------- the drive: the spine carries the coils, the shoulders carry the engines
DZ, CR, CY = 1.84, .80, TAIL
b = bm_()
AFT = T3(0, 0, DZ) @ turn(-90, "X")              # Z points aft
revolve(b, [(.40, CY - .30), (.62, CY - .16), (.84, CY), (.895, CY + .05), (.90, CY + .09), (.90, CY + .21), (.885, CY + .235), (.60, CY + .24), (.60, CY - .2)], [GREY_, GREY_, HULL, HULL, HULL, HULL, DARK, DARK], AFT, 96, closed=False, exact=True)     # noqa: F821
COILS = (CY + .52, CY + .96)
END = CY + 1.30
for y in COILS:                                  # each coil: a former, and its windings
    revolve(b, [(CR - .215, y - .165), (CR - .03, y - .165), (CR - .03, y - .130), (CR - .17, y - .130), (CR - .17, y + .130), (CR - .03, y + .130), (CR - .03, y + .165), (CR - .215, y + .165)], DARK, AFT, 96, exact=True)
    for k in range(5):
        revolve(b, [(CR - .050 + .034 * math.cos(t), y + (k - 2) * .051 + .0245 * math.sin(t)) for t in (math.tau * j / 8 for j in range(8))], COPPER, AFT, 96, exact=True)                # noqa: F821
revolve(b, [(CR - .22, END - .09), (CR + .005, END - .09), (CR + .02, END - .075), (CR + .02, END + .045), (CR + .005, END + .06), (CR - .20, END + .06), (CR - .22, END + .04)], HULL, AFT, 96, exact=True)                # noqa: F821
revolve(b, [(.30, CY + .2), (.30, END - .06), (.33, END - .04), (.33, END + .05), (.31, END + .07), (.26, END + .07), (.25, END + .01)], [DARK, STEEL, STEEL, STEEL, STEEL, DARK], AFT, 48, closed=False, exact=True)                # noqa: F821
for k in range(4):
    R_ = AFT @ turn(45 + 90 * k, "Z")
    box(b, R_ @ T3(CR - .005, 0, (CY + .2 + END) / 2), (.075, .10, END - CY - .2), STEEL, .012)                # noqa: F821
    for y in COILS:
        box(b, R_ @ T3(CR - .01, 0, y), (.11, .15, .07), BRONZE, .008)
        kit.fastener(b, R_ @ T3(CR + .046, 0, y) @ turn(90, "Y"), .014)
    for y in (END - .01, CY + .74):              # spokes
        rod(b, R_ @ V((.29, 0, y)), R_ @ V((CR - .2, 0, y)), .034, .028, STEEL, 20)                # noqa: F821
finish(b, "FieldCoils", sharp=32)
for k in range(8):                               # the gap between the two coils glows while they charge
    a0, a1 = math.tau * (k + .12) / 8, math.tau * (k + .88) / 8
    b = bm_()
    revolve(b, [(CR - .19, COILS[0] + .19), (CR - .15, COILS[0] + .185), (CR - .15, COILS[1] - .185), (CR - .19, COILS[1] - .19)], COILLIGHT, AFT, 14, arc=(a0, a1), exact=True)            # noqa: F821
    finish(b, f"FTLCell_{k + 1:02d}")
b = bm_()
revolve(b, [(.252, END + .020), (.15, END + .034), (0, END + .038)], COILLIGHT, AFT, 48, closed=False, exact=True)            # noqa: F821
finish(b, "FieldCore")

ENG_SEAMS = [-1.0, -.2, .55, 1.70, 2.36, 3.02]
for s in (1, -1):
    b, f_ = bm_(), Matrix.Scale(s, 4, X)
    for i, (y0, y1) in enumerate(zip(ENG_SEAMS, ENG_SEAMS[1:])):
        ys_ = np.linspace(y0 + .007, y1 - .007, 2 + round((y1 - y0) / .3))
        loops = [engine_ring(y0 + .007, -.035), engine_ring(y0 + .007, -.006)] + [engine_ring(min(max(y, y0 + .016), y1 - .016), .006) for y in ys_] + [engine_ring(y1 - .007, -.006), engine_ring(y1 - .007, -.035)]
        loft(b, [[f_ @ p for p in q] for q in loops], NAVY if i == 3 else (HULL, HULL2, HULL, 0, HULL2)[i], cap=False)            # noqa: F821
    loft(b, [[f_ @ p for p in engine_ring(y, -.032)] for y in np.linspace(-.98, 3.0, 12)], DARK, cap=False)
    E_ = T3(s * 1.45, 0, 1.42) @ turn(-90, "X")
    revolve(b, [(.34, 2.98), (.40, 3.01), (.40, 3.10), (.386, 3.12), (.380, 3.30), (.362, 3.33), (.334, 3.33), (.325, 3.30), (.31, 3.06), (.28, 2.90)], [DARK, STEEL, STEEL, STEEL, BRONZE, BRONZE, BRONZE, DARK, DARK], E_, 64, closed=False, exact=True)            # noqa: F821
    for k in range(12):
        a = math.tau * k / 12
        box(b, E_ @ turn(math.degrees(a), "Z") @ T3(.315, 0, 3.17), (.012, .010, .20), STEEL)            # noqa: F821
    for k in range(5):                           # heat leaves through these slots
        box(b, T3(s * (1.445 + .428), .92 + k * .13, 1.405), (.014, .062, .34), DARK, .003)
    for y, l in ((.62, .50), (1.95, .62)):       # saddles that carry it on the shoulder of the hull
        kit.rounded(b, T3(s * 1.36, y, .95), (.34, l, .26), STEEL, .030, 3)            # noqa: F821
    finish(b, "Engine_P" if s > 0 else "Engine_S", sharp=34)
    b = bm_()
    revolve(b, [(.305, 3.035), (.19, 3.055), (0, 3.065)], ENGINE, E_, 48, closed=False, exact=True)            # noqa: F821
    finish(b, f"EngineLight_0{1 if s > 0 else 2}")

# ---------------------------------------------------------------- petals: armor for the windows. Each swings on one arm of two bars round one axis, and turns at its wrist
ARMS = {}


def petal(name, p, n, s):
    bm = petal_sheet(p)
    bm.faces.index_update()
    groups_ = {}
    for f in bm.faces:
        y = outer(f).y
        groups_.setdefault("tip" if y < p["tip"] else 1 + sum(y > q for q in p["seams"]), []).append(f)
    N = out_of(bm)
    inner = bm.copy()
    for v in bm.verts:
        v.co += N[v] * .125
    b = sheet_plates(bm, groups_, lambda k: NAVY if k == "tip" else HULL, deep=.03)            # noqa: F821
    bm.free()
    sh = shell(inner, .05, .098, GREY_)            # noqa: F821
    me = bpy.data.meshes.new("tmp")
    sh.to_mesh(me)
    sh.free()
    b.from_mesh(me)
    bpy.data.meshes.remove(me)
    return b


f_side = lambda s: Matrix.Scale(s, 4, X)     # noqa: E731
n_petal = 0
for name, p in PETALS.items():
    d_ = REACH_[name]
    hub, axis, L, t0, t1, wrist, a, M0, (e_, way) = (d_[k] for k in ("hub", "axis", "L", "t0", "t1", "wrist", "folded", "M0", "e"))
    for s in (1, -1):
        n_petal += 1
        nm, f_ = f"Petal_{n_petal:02d}", f_side(s)
        b = petal(name, p, n_petal, s)
        # the petal's own frame has its origin at the wrist
        b.transform(f_ @ T3(*-wrist))
        if s < 0:
            bmesh.ops.reverse_faces(b, faces=b.faces[:])
        for k in (-1, 1):                        # the lug
            box(b, f_ @ (T3(*(axis * .11 * k)) @ Matrix((axis, e_, way)).transposed().to_4x4()), (.05, .11, .08), STEEL, .014)            # noqa: F821
        rod(b, f_ @ (axis * -.16), f_ @ (axis * .16), .024, .024, BRONZE, 20)
        rest = f_ @ (M0.to_3x3().to_4x4()) @ f_
        ob = finish(b, nm + "_Plate", recalc=False, sharp=30)
        ob.rotation_mode = "QUATERNION"
        ARMS[nm] = dict(ob=ob, s=s, hub=hub, axis=axis, L=L, t0=t0, t1=t1, e=(e_, way), q0=rest.to_quaternion(), kind=name)
        ob.location, ob.rotation_quaternion = f_ @ a, rest.to_quaternion()
        b = bm_()                                # the arm, built along +Y of its own frame, Z out of the hull, X along the axis
        for k in (-1, 1):
            rod(b, (k * .19, 0, 0), (k * .065, L - .01, 0), .036, .026, STEEL, 20)            # noqa: F821
            revolve(b, [(.060, -.045), (.060, .045)], BRONZE, T3(k * .19, 0, 0) @ turn(90, "Y"), 28, closed=False)
        rod(b, (-.26, 0, 0), (.26, 0, 0), .040, .040, STEEL, 24)            # noqa: F821
        rod(b, (-.115, L * .55, 0), (.115, L * .55, 0), .020, .020, STEEL, 16)            # noqa: F821
        box(b, (0, L, 0), (.15, .08, .07), STEEL, .015)            # noqa: F821
        arm = finish(b, nm + "_Arm")
        arm.rotation_mode = "QUATERNION"
        ARMS[nm]["arm"] = arm


def petal_pose(nm, u):
    """Sets a petal between folded (0) and closed (1)."""
    d = ARMS[nm]
    f_, (e, w) = f_side(d["s"]), d["e"]
    t = d["t0"] + (d["t1"] - d["t0"]) * u
    out_ = e * math.cos(t) + w * math.sin(t)
    d["ob"].location = f_ @ (d["hub"] + out_ * d["L"])
    k = kit.ease(.12, .88, u)
    d["ob"].rotation_quaternion = d["q0"].slerp(Quaternion(), k)
    y_, x_ = (f_.to_3x3() @ out_), (f_.to_3x3() @ d["axis"])
    d["arm"].location = f_ @ d["hub"]
    d["arm"].rotation_quaternion = Matrix((x_, y_, x_.cross(y_))).transposed().to_quaternion()


b = bm_()                                        # what the arms turn in
for nm, d in ARMS.items():
    f_ = f_side(d["s"])
    for k in (-1, 1):
        c = d["hub"] + d["axis"] * .235 * k
        M_ = Matrix((d["axis"], d["e"][0], d["e"][1])).transposed().to_4x4()
        kit.rounded(b, f_ @ T3(*(c - d["e"][1] * .05)) @ M_, (.045, .15, .15), STEEL, .012)            # noqa: F821
finish(b, "PetalHinges")
for nm in ARMS:
    petal_pose(nm, 0)

# ================================================================ what stands on the hull
WHOLE = mirrored(BASE.copy())
SKIN_TREE = tree_of(WHOLE)


def onto(p, d):
    """Where a line from p along d meets the hull: a frame with Z out of it and Y up, or forward where up is out."""
    q, n, _, _ = SKIN_TREE.ray_cast(V(p), V(d).normalized())
    assert q is not None, ("no hull", p, d)
    n = -n if n.dot(V(d)) > 0 else n
    return kit.facing(q, n, up=-Y if abs(n.z) > .8 else Z)


def tell(name, at, out_, parent=None, **words):
    e = empty(name, at, out_, parent)
    for k, v in words.items():
        e[k] = v
    return e


names = os.path.join(tempfile.gettempdir(), "good_errand_marks.png")
subprocess.run(["python", "-c", """
import sys
from PIL import Image, ImageDraw, ImageFont
im = Image.new("RGB", (2048, 512), (148, 150, 151))
d = ImageDraw.Draw(im)
f = lambda h: ImageFont.truetype("bahnschrift.ttf", h)
d.text((1024, 128), "GOOD ERRAND", font=f(214), fill=(16, 26, 52), anchor="mm")
d.rectangle((0, 256, 2048, 512), fill=(20, 24, 30))
d.text((512, 384), "RESCUE", font=f(170), fill=(222, 224, 226), anchor="mm")
d.text((1536, 384), "NO STEP", font=f(170), fill=(222, 224, 226), anchor="mm")
im.save(sys.argv[1])
""", names], check=True)
MARKS_ = kit.add(kit.material("Hull letters", (.5, .5, .5), 0, .5))
kit.picture(MARKS_, bpy.data.images.load(names), "Base Color")


def letters(bm, m, w, h, rect, over=.0075):
    """A word from the sheet on a slightly raised plate. m: its middle on the surface."""
    kit.rounded(bm, m @ T3(0, 0, over - .004), (w + .02, h + .02, .010), DARK if rect[1] else PEARL, .003)
    lay, drawn = bm.loops.layers.uv.verify(), bm.faces.layers.int.get("drawn") or bm.faces.layers.int.new("drawn")
    f = bm.faces.new([bm.verts.new(m @ V((u * w / 2, v * h / 2, over + .0015))) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    f.material_index, f[drawn] = MARKS_, 1
    for l, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        l[lay].uv = rect[0] + u * rect[2], (1 - rect[1] - rect[3]) + v * rect[3]


b = bm_()
# ---------------------------------------------------------------- the spine: a hatch to the coils, heat vents, rails for whoever works up there
m = onto((0, .35, 4), -Z)
at_ = kit.flat_at(m @ T3(-.34, -.46, .004))
kit.framed(b, at_, .68, .92, r=.07, rim=.035, high=.018, mat=STEEL, bend=1, fill=DARK)            # noqa: F821
kit.rounded(b, m @ T3(0, 0, .014), (.585, .825, .020), HULL2, .008, 2)            # noqa: F821
for s in (1, -1):
    for y in (-.33, 0, .33):
        kit.fastener(b, m @ T3(s * .255, y, .0245), .013)
    box(b, m @ T3(s * .20, -.465, .020), (.09, .07, .035), BRONZE, .006)
duty_kit.grab(b, [m @ V(q) for q in ((-.12, .28, .022), (-.118, .28, .075), (.118, .28, .075), (.12, .28, .022))], .012, BRONZE)
letters(b, m @ T3(0, -.05, .0245), .40, .10, (.5, .5, .5, .5), .003)
m = onto((0, 2.05, 4), -Z)
kit.vent(b, kit.flat_at(m @ T3(-.27, -.36, .006)), .54, .30, 7)
kit.vent(b, kit.flat_at(m @ T3(-.27, .04, .006)), .54, .30, 7)
for s in (1, -1):
    for y in (1.05, 1.95):                       # the coils give off their heat on both flanks
        m = onto((s * 4, y + .10, 1.72 if y < 1.5 else 1.84), (-s, 0, 0))
        kit.vent(b, kit.flat_at(m @ T3(-.31, -.17, .009)), .62, .34, 8)
    rail = [onto((s * .30, y, 5), -Z) @ V((0, 0, h)) for y, h in ((-.62, 0), (-.60, .085), (1.28, .085), (1.30, 0))]
    duty_kit.grab(b, rail, .014, BRONZE)
    q = onto((s * .30, .34, 5), -Z)
    rod(b, q @ V((0, 0, -.01)), q @ V((0, 0, .15)), .010, .010, BRONZE, 12)
    for y in (-3.35, 3.15):                      # eyes to lift the craft by
        m = onto((s * (.25 if y < 0 else .22), y, 5), -Z)
        sweep(b, [m @ V((.060 * math.cos(a), 0, .062 * math.sin(a) + .004)) for a in np.linspace(-.1, math.pi + .1, 16)], .014, BRONZE, 12)
        kit.rounded(b, m @ T3(0, 0, .006), (.19, .08, .018), STEEL, .006)            # noqa: F821
    # the way up to the roof, and hands for whoever boards
    for z in (-.62, -.24, .14):
        m = onto((s * 5, 2.18, z), (-s, 0, 0))
        duty_kit.grab(b, [m @ V(q) for q in ((-.14, 0, 0), (-.138, 0, .07), (.138, 0, .07), (.14, 0, 0))], .013, BRONZE)
    m = onto((s * 5, 1.42, -.42), (-s, 0, 0))
    letters(b, m, .98, .1225 * 1.9 / 1.9, (0, 0, 1, .5))
    m = onto((s * 5, 1.42, -.60), (-s, 0, 0))
    letters(b, m, .30, .075, (0, .5, .5, .5))
    for y, z in ((1.30, -.80), (2.05, .30)):     # where hoses and cables of a bay plug in
        m = onto((s * 5, y, z), (-s, 0, 0))
        kit.plate(b, kit.flat_at(m @ T3(-.15, -.11, .002)), .30, .22, HULL2, .012, .03)            # noqa: F821
# the antenna
for x, y, h in ((.0, 2.72, .42),):
    m = onto((x, y, 5), -Z)
    loft(b, [[m @ V((px * k, py * k - .10 * (1 - k), z)) for px, py in ((-.014, 0), (0, -.13), (.014, 0), (0, .16))] for z, k in ((-.01, 1), (h * .9, .62), (h, .45))], GREY_)            # noqa: F821
    kit.rounded(b, m @ T3(0, 0, .005), (.09, .40, .018), STEEL, .006)            # noqa: F821
finish(b, "HullFittings", sharp=34)

# ---------------------------------------------------------------- thrusters that turn and shift it
JETS = [((s * 5, -4.05, -1.02), (-s, 0, 0)) for s in (1, -1)] + [((s * .95, -4.35, -5), (0, 0, 1)) for s in (1, -1)] + [((s * .42, -3.28, 5), (0, 0, -1)) for s in (1, -1)] \
    + [((s * 5, 2.98, 1.90), (-s, 0, 0)) for s in (1, -1)] + [((s * .22, 2.90, 5), (0, 0, -1)) for s in (1, -1)]
b, jets = bm_(), 0


def jet(m):
    global jets
    jets += 1
    revolve(b, [(.105, -.03), (.105, .012), (.098, .020), (.072, .020), (.064, .012), (.040, -.045), (0, -.05)], [STEEL, STEEL, STEEL, BRONZE, DARK, DARK], m, 32, closed=False)            # noqa: F821
    empty(f"RCS_{jets:02d}", m @ V((0, 0, .03)), m.to_3x3() @ Z)


for p, d in JETS:
    jet(onto(p, d))
for s in (1, -1):                                # down at the stern, and two that brake
    jet(kit.facing((s * .62, 3.15, UNDER), -Z, up=Y))
for s in (1, -1):
    m = onto((s * 1.62, -7, -1.30), (-s * .10, 1, 0))
    jet(m)
finish(b, "Thrusters")

# ---------------------------------------------------------------- chin: the beam to starboard, the tractor beam to port, a landing light in each
b = bm_()
for s in (1, -1):
    c_ = V((s * 1.28, 0, -1.68))
    A_ = T3(*c_) @ turn(90, "X")                 # Z to the bow
    revolve(b, [(.10, 4.10), (.17, 4.45), (.205, 4.9), (.205, 5.42), (.195, 5.47), (.16, 5.47), (.15, 5.44), (.15, 5.20)], [HULL, HULL, HULL, STEEL, STEEL, STEEL, DARK], A_, 48, closed=False, exact=True)            # noqa: F821
    revolve(b, [(0, 5.22), (.150, 5.22)], DARK, A_, 48, closed=False)
    m = onto((s * .62, -5.05, -5), Z)
    revolve(b, [(.115, -.02), (.115, .020), (.100, .030), (.090, .020)], STEEL, m, 40, closed=False)            # noqa: F821
    revolve(b, [(.092, .012), (.05, .016), (0, .017)], LANDING, m, 40, closed=False)            # noqa: F821
finish(b, "ChinPods")
gun = pivot("Beam_01", (-1.28, -5.18, -1.68))
b = bm_()
A_ = turn(90, "X")
revolve(b, [(0, -.10), (.125, -.10), (.125, .10), (.095, .13), (.095, .22), (.062, .245), (.055, .20), (0, .19)], [STEEL, STEEL, BRONZE, STEEL, BRONZE, DARK, COILLIGHT], A_, 40, closed=False, exact=True)            # noqa: F821
for k in range(3):
    revolve(b, [(.100, .145 + .025 * k), (.108, .150 + .025 * k), (.108, .158 + .025 * k), (.100, .163 + .025 * k)], BRONZE, A_, 40, closed=False, exact=True)
finish(b, "Beam_01_Barrel", gun)
empty("Muzzle_01", (0, -.27, 0), (0, -1, 0), gun)
clip("Weapons_Deploy", gun, "location", [(1, tuple(gun.location)), (30, (-1.28, -5.62, -1.68))])
b = bm_()
A_ = T3(1.28, 0, -1.68) @ turn(90, "X")
revolve(b, [(.145, 5.24), (.130, 5.37), (.085, 5.40), (.070, 5.32), (0, 5.30)], [STEEL, BRONZE, DARK, kit.FIELD], A_, 40, closed=False)            # noqa: F821
for k in range(6):
    box(b, A_ @ turn(60 * k, "Z") @ T3(.100, 0, 5.385), (.07, .016, .06), STEEL, .004)            # noqa: F821
finish(b, "TractorEmitter")
empty("Tractor_01", (1.28, -5.45, -1.68), (0, -1, 0))

# ---------------------------------------------------------------- shield emitters and running lights
b = bm_()
for p, d in [((s * 5, -3.62, -.78), (-s, 0, 0)) for s in (1, -1)] + [((s * 5, 2.55, -.62), (-s, 0, 0)) for s in (1, -1)] + [((0, -.72, 5), (0, 0, -1)), ((0, -.9, -5), (0, 0, 1))]:
    m = onto(p, d)
    revolve(b, [(.095, -.02), (.095, .022), (.080, .034), (.058, .034), (.052, .024)], [STEEL, BRONZE, BRONZE, DARK], m, 32, closed=False)            # noqa: F821
    revolve(b, [(.053, .022), (.040, .040), (0, .047)], SHIELDNODE, m, 32, closed=False)            # noqa: F821
finish(b, "ShieldEmitters")
LIGHTS = [(T3(1.45 + .428, 1.98, 1.42) @ turn(90, "Y"), PORT_, [1, .03, .02], None), (T3(-1.45 - .428, 1.98, 1.42) @ turn(-90, "Y"), STAR_, [.02, 1, .12], None),            # noqa: F821
          (T3(0, END + .06, DZ + .79) @ turn(-90, "X"), WHITE_, [1, .95, .85], None), (onto((0, 2.45, 5), -Z), WHITE_, [1, .95, .85], (.15, 1.35)), (onto((0, .9, -5), Z), WHITE_, [1, .95, .85], (.15, 1.35))]            # noqa: F821
b = bm_()
for k, (m, mat, color, beat) in enumerate(LIGHTS, 1):
    revolve(b, [(.052, -.02), (.052, .010), (.044, .016), (.036, .014)], STEEL, m, 28, closed=False)            # noqa: F821
    revolve(b, [(.038, .010), (.034, .030), (.018, .044), (0, .048)], mat, m, 28, closed=False)
    tell(f"RunningLight_{k:02d}", m @ V((0, 0, .05)), m.to_3x3() @ Z, color=color, candela=900 if beat else 250, **(dict(seconds_on=beat[0], seconds_off=beat[1]) if beat else {}))
finish(b, "RunningLights")
for n in (1, 2):
    e = bpy.data.objects[f"EngineLight_{n:02d}"]
    e["color"], e["candela"] = [.35, .55, 1.0], 30000
    s = 1 if n == 1 else -1
    empty(f"Main_{n:02d}", (s * 1.45, 3.36, 1.42), Y)
empty("FTL_01", (0, END + .1, DZ), Y)
for k in range(8):
    kit.clip("FTL_Charge", bpy.data.objects[f"FTLCell_{k + 1:02d}"], "scale", [(1, (.9, 1, .9)), (8 + k * 4, (.9, 1, .9)), (18 + k * 4, (1, 1, 1)), (72, (1.02, 1, 1.02)), (90, (1, 1, 1))])

# ================================================================ legs: each swings out of its well, and can stand on ground that lies higher or lower than the next
HIP = 1.50
LEG, REACH = 1.16, .47                           # hip to sole, and how much longer or shorter a leg can get
legs = []
b = bm_()
for n, (s, k) in enumerate(((1, 0), (-1, 0), (1, 1), (-1, 1)), 1):
    y0, y1 = WELLS[k]
    hy, fold = (y0 + .20, 1) if k == 0 else (y1 - .20, -1)
    hip = V((s * HIP, hy, -1.305))
    foot = V((s * 1.98, hy + (-.10 if k == 0 else .10), G))
    down = (foot - hip).normalized()
    L_leg = (foot - hip).length
    flat = V((0, fold, 0)).normalized()
    # the leg's own frame: -Z along it, Y to the bow when it is down
    frame_ = lambda d: Matrix(((Y.cross(-d)).normalized(), (-d).cross(Y.cross(-d)).normalized(), -d)).transposed()     # noqa: E731
    q1 = frame_(down).to_quaternion()
    q0 = down.rotation_difference(flat) @ q1
    g = pivot(f"Gear_{n:02d}", hip)
    g.rotation_mode = "QUATERNION"
    g["reach_m"], g["foot_tilt_deg"] = [-REACH, REACH], 15
    c = bm_()
    rod(c, (-.15, 0, 0), (.15, 0, 0), .080, .080, STEEL, 32)            # noqa: F821
    for x in (-.15, .15):
        revolve(c, [(.055, 0), (.055, .010), (.04, .014), (0, .018)], BRONZE, T3(x, 0, 0) @ turn(90 if x > 0 else -90, "Y"), 24, closed=False)
    revolve(c, [(.0, .10), (.085, .10), (.115, .07), (.128, 0), (.128, -.40), (.142, -.42), (.142, -.54), (.132, -.56), (.106, -.56)], [STEEL, STEEL, STEEL, HULL, STEEL, STEEL, STEEL], Matrix(), 40, closed=False, exact=True)            # noqa: F821
    bow = -1 if k == 0 else 1                    # the side that looks down when it is folded
    box(c, (0, bow * .135, -.28), (.15, .060, .36), HULL2, .018)            # noqa: F821
    for x in (-.05, .05):
        kit.fastener(c, T3(x, bow * .1655, -.16) @ turn(-90 * bow, "X"), .010)
    rod(c, (-s * .155, 0, -.10), (-s * .155, 0, -.50), .024, .024, BRONZE, 16)
    finish(c, f"Gear_{n:02d}_Housing", g)
    st = pivot(f"Gear_{n:02d}_Strut", (0, 0, -.28), g)
    c = bm_()
    revolve(c, [(.095, .26), (.095, -.56), (.108, -.575), (.108, -.60), (.078, -.60)], [BRONZE, STEEL, STEEL, STEEL], Matrix(), 32, closed=False, exact=True)            # noqa: F821
    finish(c, f"Gear_{n:02d}_Strut_Mesh", st)
    sl = pivot(f"Gear_{n:02d}_Slide", (0, 0, 0), st)
    tip = L_leg - .28 - .085
    c = bm_()
    rod(c, (0, 0, .24), (0, 0, -tip), .074, .074, BRONZE, 28)
    kit.ball(c, T3(0, 0, -tip), (.088, .088, .088), STEEL, 20)            # noqa: F821
    finish(c, f"Gear_{n:02d}_Slide_Mesh", sl)
    ft = pivot(f"Gear_{n:02d}_Foot", (0, 0, -tip), sl)
    ft.rotation_mode = "QUATERNION"
    c = bm_()
    pad = lambda w, h, r, z: [V((x, y, z)) for x, y in round_rect(-w, w, -h, h, r, 5)]     # noqa: E731
    loft(c, [pad(.11, .15, .09, -.005), pad(.185, .215, .12, -.030), pad(.20, .23, .13, -.040), pad(.20, .23, .13, -.066)], STEEL)            # noqa: F821
    loft(c, [pad(.175, .205, .11, -.060), pad(.175, .205, .11, -.084)], DARK)
    for y in (-.14, .14):
        box(c, (0, y, -.020), (.20, .022, .050), HULL2, .006)            # noqa: F821
    revolve(c, [(.118, -.02), (.118, .018), (.098, .030), (.088, .018)], STEEL, Matrix(), 32, closed=False)            # noqa: F821
    finish(c, f"Gear_{n:02d}_Foot_Mesh", ft)
    kit.solid(f"Collision_Gear_{n:02d}_Foot", (0, 0, -.045), (.40, .46, .08), ft)
    kit.solid(f"Collision_Gear_{n:02d}", (0, 0, -.35), (.26, .26, .9), g)
    tilt = Quaternion(Y, s * math.atan2(.47, .60))                 # folded, its sole lies along the slanted side of the hull
    way = [q0.slerp(q1, kit.ease(0, 1, t)) for t in np.linspace(0, 1, 9)]
    for i in range(1, 9):
        way[i].make_compatible(way[i - 1])
    clip("Gear_Deploy", g, "rotation_quaternion", [(1, tuple(way[0])), (14, tuple(way[0]))] + [(14 + 5 * i, tuple(q)) for i, q in enumerate(way) if i], linear=True)
    sole = [q.inverted() @ tilt.slerp(Quaternion(), i / 8) for i, q in enumerate(way)]
    for i in range(1, 9):
        sole[i].make_compatible(sole[i - 1])
    ft.rotation_quaternion = sole[0]
    clip("Gear_Deploy", ft, "rotation_quaternion", [(1, tuple(sole[0])), (14, tuple(sole[0]))] + [(14 + 5 * i, tuple(q)) for i, q in enumerate(sole) if i], linear=True)
    clip("Gear_Deploy", sl, "location", [(1, (0, 0, .13)), (34, (0, 0, .13)), (54, (0, 0, 0))])         # drawn in, or the foot would not fit the well
    for word, d in (("Longer", -REACH), ("Shorter", REACH)):
        clip(f"Gear_{n:02d}_{word}", st, "location", [(1, (0, 0, -.28)), (30, (0, 0, -.28 + d / 2))])
        clip(f"Gear_{n:02d}_{word}", sl, "location", [(1, (0, 0, 0)), (30, (0, 0, d / 2))])
    legs.append((g, ft, foot, s, k))
    for x in (-.18, .18):                        # the bearing that carries it
        box(b, hip + V((x * (1 if x * s < 0 else .97), 0, .075)), (.045, .16, .15), STEEL, .010)            # noqa: F821
    rod(b, hip + V((-s * .17, fold * .10, .06)), hip + V((-s * .17, fold * .9, .06)), .030, .030, BRONZE, 16)
# the wells' insides: under the floor, so the whole depth of the belly is free
for s in (1, -1):
    for y0, y1 in WELLS:
        sec = lambda y: [V((s * x, y, z)) for x, z in ((1.24, -1.575), (1.24, -1.150), (1.98, -1.150), (2.06, -1.13))]     # noqa: E731
        loft(b, [sec(y0 + .015), sec(y1 - .015)], GREY_, closed=False, cap=False)            # noqa: F821
        for y in (y0 + .015, y1 - .015):
            f = b.faces.new([b.verts.new(p) for p in sec(y) + [V((s * 1.47, y, -1.57))]])
            f.material_index = GREY_            # noqa: F821
        for k in range(3):
            y = y0 + (y1 - y0) * (k + 1) / 4
            box(b, V((s * 1.64, y, -1.156)), (.70, .05, .012), DARK, .004)
        sweep(b, [V((s * 1.285, y0 + .03, -1.30)), V((s * 1.285, y1 - .03, -1.30))], .014, BRONZE, 12)
        sweep(b, [V((s * 1.285, y0 + .03, -1.35)), V((s * 1.285, y1 - .03, -1.35))], .010, DARK, 12)
finish(b, "GearWells", recalc=True)
for n, (s, k) in enumerate(((1, 0), (-1, 0), (1, 1), (-1, 1)), 1):       # the covers, hinged along the hard edge of the hull
    y0, y1 = WELLS[k]
    w_ = skin(y0 - .2, y1 + .2)
    cut(w_, [*WELL, ((0, 0, -1.158), (0, 0, 1)), ((0, y0, 0), (0, 1, 0)), ((0, y1, 0), (0, 1, 0))])
    keep(w_, lambda c: in_well(c) and c.z < -1.158)
    w_ = sheet_plates(w_, {"a": w_.faces[:]}, HULL, deep=.030)            # noqa: F821
    ins = [f for f in w_.faces]
    hi = [V((s * (chine(y) + .004), y, -1.152)) for y in (y0, y1)]
    hinge = (hi[0] + hi[1]) / 2
    w_.transform(T3(*(-V((s * hinge.x, hinge.y, hinge.z)))))
    if s < 0:
        w_.transform(Matrix.Scale(-1, 4, X))
        bmesh.ops.reverse_faces(w_, faces=w_.faces[:])
    d = pivot(f"Gear_{n:02d}_Door", hinge)
    for y in (y0 + .25, y1 - .25):
        box(w_, (-s * .07, y - hinge.y, .015), (.10, .07, .03), STEEL, .006)            # noqa: F821
    finish(w_, f"Gear_{n:02d}_Door_Plate", d, recalc=False)
    d.rotation_mode = "QUATERNION"
    shut = Quaternion((hi[1] - hi[0]).normalized(), -s * rad(66))               # round the edge, which the swell of the flank sets at an angle
    clip("Gear_Deploy", d, "rotation_quaternion", [(1, (1, 0, 0, 0)), (16, tuple(shut)), (54, tuple(shut))])
empty("Gear_Contact", (0, 0, G), -Y)

# ================================================================ the ramp is the stern door. Its lip lies folded on its inside, and the floor of the cabin runs on over both
RT = .10                                         # thickness
AX = V((0, stern(F - .02), F - .02)) - n_ * RT   # the hinge, on the inner face, at the floor's edge
up_ = V((0, -.30, 1)).normalized()
RL = (DOOR[2] - .012 - AX.z + RT * n_.z * 0) / up_.z
LL, LT = 4.24 - RL, .055
ramp = pivot("Ramp", AX)
OPEN = math.degrees(math.atan2(up_.z, up_.y)) + math.degrees(math.asin((AX.z - G - LT) / (RL + LL)))
print("RAMP panel", round(RL, 2), "lip", round(LL, 2), "slope", round(math.degrees(math.asin((AX.z - G) / (RL + LL))), 1), "turns", round(OPEN, 1))
RF = Matrix((X, up_, n_)).transposed().to_4x4()                    # X port, Y along the ramp, Z out of the hull when shut
W2 = .958
b = bm_()
loft(b, [[RF @ V((x, y, z)) for x, y in round_rect(-w, w, .004, RL - g, .06, 6)] for w, g, z in ((W2, 0, .004), (W2, 0, RT - .010), (W2 - .009, .009, RT - .001))], HULL)            # noqa: F821
for y in (RL * .36, RL * .70):                   # joints and a hand lever on the outside
    box(b, RF @ T3(0, y, RT - .001), (2 * W2 - .02, .008, .002), DARK, 0)
duty_kit.grab(b, [RF @ T3(.62, .95, RT) @ V(q) for q in ((0, -.12, 0), (0, -.118, .05), (0, .118, .05), (0, .12, 0))], .012, BRONZE)
letters(b, RF @ T3(-.45, 1.30, RT - .001), .46, .115, (0, .5, .5, .5))
for k in range(int(RL / .17)):                   # treads
    box(b, RF @ T3(0, .10 + k * .17, .004), (1.66, .022, .010), DARK, .003)
for s in (1, -1):
    box(b, RF @ T3(s * .915, RL / 2, .006), (.055, RL - .10, .014), BRONZE, .004)
finish(b, "Ramp_Panel", ramp)
lip = pivot("Ramp_Lip", RF @ V((0, RL - .015, -.006)), ramp)
b = bm_()
loft(b, [[RF @ V((x, -y, -z)) for x, y in round_rect(-.90, .90, .02, LL, .05, 5)] for z in (.004, LT - .012, LT)], STEEL)            # noqa: F821
for k in range(int(LL / .17)):
    box(b, RF @ T3(0, -(.10 + k * .17), -LT - .002), (1.50, .022, .008), DARK, .002)           # ribs below
for s in (1, -1):
    rod(b, RF @ V((s * .60, 0, 0)), RF @ V((s * .82, 0, 0)), .020, .020, BRONZE, 18)
finish(b, "Ramp_Lip_Panel", lip)
b = bm_()
for k in range(int(LL / .17) - 1):
    box(b, RF @ T3(0, -(.14 + k * .17), -.003), (1.50, .022, .006), DARK, .002)               # treads, which lie against the panel when folded
for s in (1, -1):
    box(b, RF @ T3(s * .84, -LL / 2, -.003), (.05, LL - .16, .006), kit.GUIDE, .002)
finish(b, "Ramp_Lip_Treads", lip)
clip("Hatch_Open", ramp, "rotation_euler", [(1, (0, 0, 0)), (10, (rad(-4), 0, 0)), (60, (rad(-OPEN), 0, 0))])
clip("Hatch_Open", lip, "rotation_euler", [(1, (0, 0, 0)), (44, (0, 0, 0)), (84, (rad(-180), 0, 0))])
STEEP = [math.degrees(math.asin((AX.z - G - LT + d) / (RL + LL))) for d in (-1.18, 0, .72)]
for word, k in (("Higher", 0), ("Lower", 2)):    # for ground at the ramp's foot that lies higher or lower. They begin where Hatch_Open ends
    clip(f"Ramp_{word}", ramp, "rotation_euler", [(1, (rad(-OPEN), 0, 0)), (30, (rad(-OPEN + STEEP[1] - STEEP[k]), 0, 0))])
ramp["foot_lower_m"], ramp["foot_higher_m"] = .72, 1.18
b = bm_()
for s in (1, -1):                                # hinge barrels and the two drives that turn the ramp
    rod(b, AX + V((s * .50, .0, -.035)), AX + V((s * .94, .0, -.035)), .030, .030, STEEL, 20)            # noqa: F821
finish(b, "Ramp_Hinge")

# ================================================================ inside
HEAD = .95                                       # the ceiling behind the pilots: 2.05 m over the floor
BULK = (-.12, -.02)                              # between cabin and airlock
DUTY = -3.05                                     # the pilots sit before this line
PF = EYE.z - 1.294                               # their platform, so that the eyes of whoever sits there are at EYE
PX, PY = .92, -4.58                              # its inner and front edge
STEPS = [(-3.78, F - .17), (-4.08, F - .34), (-4.38, F - .51)]           # the aisle goes down to the collar
LOW_ = STEPS[-1][1]
inside = pivot("Inside")
inside["visible_within_m"] = 120
AID = kit.add(kit.material("First aid green", (.015, .24, .085), 0, .4))
put = lambda b, name, **kw: finish(b, name, inside, **kw)     # noqa: E731


def liner():
    """The port wall as a sheet that looks into the cabin. Round the pilots it is the hull drawn in by its thickness. Farther aft it also stays clear of the pockets that the petals lie in."""
    bm = skin(-5.5, -2.9)
    cut(bm, PANES)
    cut(bm, [((0, DUTY, 0), (0, 1, 0)), ((0, -5.44, 0), (0, 1, 0)), ((0, -4.5, 0), (0, 1, 0)), ((0, 0, -1.78), (0, 0, 1)), ((0, 0, F - .2), (0, 0, 1))])
    keep(bm, lambda c: -5.44 < c.y < DUTY and not is_glass(c) and not is_frame(c) and c.z > (F - .2 if c.y > -4.5 else -1.78))
    cut(bm, [((0, 0, -.42), (0, 0, 1)), ((0, -3.9, 0), (0, 1, 0))])
    N = out_of(bm)
    for v in bm.verts:
        v.co -= N[v] * .12
    hull_, ys, zs = tree_of(BASE), np.linspace(DUTY, 2.95, 61), np.linspace(F - .2, HEAD + .12, 28)
    far = np.array([[(lambda q: q[0].x if q[0] is not None else 1.0)(hull_.ray_cast(V((.2, y, z)), X)) for z in zs] for y in ys])
    roll = lambda a, r, f: np.array([[f(a[max(i - r, 0):i + r + 1, max(j - r, 0):j + r + 1]) for j in range(a.shape[1])] for i in range(a.shape[0])])     # noqa: E731
    far = roll(roll(far, 2, np.min), 2, np.mean) - .085
    vs = [[bm.verts.new(V((far[i, j], ys[i], zs[j]))) for j in range(len(zs))] for i in range(len(ys))]
    for p, q in zip(vs, vs[1:]):
        for j in range(len(zs) - 1):
            bm.faces.new((p[j], q[j], q[j + 1], p[j + 1]))
    aft = lambda f: outer(f).y > DUTY     # noqa: E731
    wall_ = V(SLANT[0]) - n_ * .155
    cut(bm, [((0, y, 0), (0, 1, 0)) for y in (-2.03, -1.10, *BULK, .72, 1.5)] + [((0, 0, z), (0, 0, 1)) for z in (-.42, .36)] + [(tuple(wall_), tuple(n_))], aft)
    keep(bm, lambda c: c.y < DUTY or (c - wall_).dot(n_) < 0 and not BULK[0] < c.y < BULK[1])
    bm.normal_update()
    for f in bm.faces:                           # all of it looks at the middle of the cabin
        c = outer(f)
        if f.normal.dot(V((-c.x, 0, .2 - c.z))) < 0:
            f.normal_flip()
    bm.normal_update()
    return bm


L_ = liner()
LINER = tree_of(mirrored(L_.copy()))


def wall_x(y, z):
    """How far the cabin reaches to port at a place."""
    q = LINER.ray_cast(V((.3, y, z)), X)[0]
    return q.x if q is not None else 1.9


L_.faces.index_update()
groups = {}
for f in L_.faces:
    c = outer(f)
    groups.setdefault((sum(c.y > y for y in (-3.9, DUTY, -2.03, -1.10, BULK[0], .72, 1.5)), (c.z > -.42) + (c.z > .36) * (c.y > DUTY)), []).append(f)
wall_mat = lambda k: kit.BLUE if k[1] == 0 and k[0] > 1 else MATT if k[0] < 2 else kit.PALE     # noqa: E731,F821
put(mirrored(sheet_plates(L_, groups, wall_mat, gap=.004, edge=.006, up=.004, deep=.03)), "Walls", recalc=False, sharp=28)
b = bm_()
me_ = bpy.data.meshes.new("tmp")
L_.to_mesh(me_)
b.from_mesh(me_)
b.normal_update()
for v in b.verts:
    v.co -= v.normal * .026
for f in b.faces:
    f.material_index = DARK
put(mirrored(b), "WallsUnder", recalc=False)
L_.free()

# the reveals of the windows, and the thin dark ring that the collar's frame shows inside
bm = BASE.copy()
cut(bm, PANES)
region = {f for f in bm.faces if outer(f).y > Y0 + .001 and (is_glass(outer(f)) or is_frame(outer(f)))}
N, b = out_of(bm), bm_()
for e in bm.edges:
    fs = [f for f in e.link_faces if f in region]
    if len(fs) != 1 or len(e.link_faces) != 2 or max(v.co.y for v in e.verts) < Y0 + .01:
        continue
    p, q = [v.co - N[v] * .045 for v in e.verts], [v.co - N[v] * .150 for v in e.verts]
    f = b.faces.new([b.verts.new(c) for c in (p[0], p[1], q[1], q[0])])
    f.normal_update()
    if f.normal.dot(outer(fs[0]) - f.calc_center_median()) < 0:
        f.normal_flip()
bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-4)
for f in b.faces:
    f.material_index = MATT            # noqa: F821
bm.free()
put(mirrored(b), "WindowReveals", recalc=False)
b, rim = bm_(), []
for k in range(96):
    a = math.tau * k / 96
    d = V((math.cos(a), 0, math.sin(a)))
    q, n, _, _ = SKIN_TREE.ray_cast(V((0, Y0 + .03, CZ)), d)
    rim.append((q - d * .125, d))
loops = [[p for p, _ in rim], [p + Y * .05 - d * .05 for p, d in rim], [V((0, -5.43, CZ)) + d * 1.02 for _, d in rim], [V((0, -5.365, CZ)) + d * .90 for _, d in rim], [V((0, -5.335, CZ)) + d * .862 for _, d in rim], [V((0, -5.345, CZ)) + d * .84 for _, d in rim]]
loft(b, loops, MATT, cap=False)            # noqa: F821
b.normal_update()
if sum(f.normal.y for f in b.faces) < 0:
    bmesh.ops.reverse_faces(b, faces=b.faces[:])
put(b, "CollarRing", recalc=False)

# ---------------------------------------------------------------- floors, steps, the pilots' platforms


def deck(b, y0, y1, z, mat, x0=None, x1=None, up=True, n=None):
    """A level sheet from wall to wall, or from x0 to x1."""
    n = n or max(1, round(abs(y1 - y0) / .3))
    rows = []
    for k in range(n + 1):
        y = y0 + (y1 - y0) * k / n
        w = wall_x(min(max(y, -5.2), 2.6), z + (.03 if up else -.03)) + .035
        rows.append((V((-w if x0 is None else x0, y, z)), V((w if x1 is None else x1, y, z))))
    lanes = [0, 1]
    vs = [[b.verts.new(p.lerp(q, t)) for t in lanes] for p, q in rows]
    out = []
    for p, q in zip(vs, vs[1:]):
        f = b.faces.new((p[0], p[1], q[1], q[0]))
        f.normal_update()
        if (f.normal.z < 0) == up:
            f.normal_flip()
        f.material_index = mat
        out.append(f)
    return out


def plates_of(make, mat, name, **kw):
    s, groups_ = bm_(), {}
    make(s, groups_)
    bmesh.ops.remove_doubles(s, verts=s.verts, dist=1e-5)
    s.normal_update()
    o = sheet_plates(s, groups_, mat, **{"gap": .004, "edge": .005, "up": .003, "deep": .03, **kw})
    s.free()
    return o


b = bm_()
lanes = [(None, -.78), (-.74, .74), (.78, None)]
for y0, y1 in ((-3.03, -2.05), (-2.05, -1.08), (-1.08, BULK[0] - .01), (BULK[1] + .01, 1.2), (1.2, stern(F) - .10)):
    for x0, x1 in lanes:
        s = bm_()
        fs = deck(s, y0, y1, F - .003, 0, x0, x1)
        s.normal_update()
        o = sheet_plates(s, {1: fs}, kit.DECK if x0 == -.74 else kit.WORKDECK, gap=.004, edge=.004, up=.003, deep=.03)
        me_ = bpy.data.meshes.new("tmp")
        o.to_mesh(me_)
        b.from_mesh(me_)
        o.free()
        s.free()
deck(b, DUTY + .02, stern(F) - .05, F - .035, DARK)
for s in (1, -1):                                # a line of light along the aisle
    box(b, (s * .76, (DUTY + BULK[0]) / 2, F - .012), (.022, BULK[0] - DUTY - .04, .014), kit.GUIDE, .002)
    box(b, (s * .76, (BULK[1] + stern(F) - .12) / 2, F - .012), (.022, stern(F) - .16 - BULK[1], .014), kit.GUIDE, .002)
    for y in (-2.6, -1.5, 1.05, 2.05):           # rings to lash things to
        revolve(b, [(.040, -.006), (.040, .003), (.032, .004), (.030, -.004), (0, -.004)], [STEEL, STEEL, DARK, DARK], T3(s * .60, y, F), 24, closed=False)            # noqa: F821
        box(b, (s * .60, y, F - .001), (.010, .056, .008), BRONZE, .002)
put(b, "Floor", sharp=30, recalc=False)
b = bm_()
edges_ = [(DUTY, F)] + STEPS + [(-5.30, None)]
for k in range(4):                               # aisle forward, then three steps down to the collar
    z, y0, y1 = (F, F - .17, F - .34, F - .51)[k], edges_[k][0], edges_[k + 1][0]
    w = PX + .01 if k < 3 else PX
    box(b, (0, (y0 + y1) / 2, z - .020), (2 * w, y0 - y1 - .004, .040), kit.DECK, .006)
    if k:
        box(b, (0, y0 - .008, z + .080), (2 * w, .012, .158), SHADE, .003)
        box(b, (0, y0 + .016, z + .172), (1.70, .032, .008), BRONZE, .002)           # nosing, and light on the next step
        box(b, (0, y0 - .016, z + .146), (1.60, .010, .012), kit.GUIDE, .002)
put(b, "Aisle")
b = bm_()
for s in (1, -1):
    sgn = (lambda q: q) if s > 0 else (lambda q: (q[1], q[0]))
    o = bm_()
    deck(o, PY + .03, DUTY - .0, PF, kit.WORKDECK, *((PX, None) if s > 0 else (None, -PX)))
    for f in o.faces:
        f.material_index = kit.WORKDECK
    me_ = bpy.data.meshes.new("tmp")
    o.to_mesh(me_)
    b.from_mesh(me_)
    o.free()
    w = wall_x(PY, PF - .1)
    for z0, z1, y0, y1 in ((F - .02, PF - .035, DUTY, STEPS[0][0]), (F - .19, PF - .035, STEPS[0][0], STEPS[1][0]), (F - .36, PF - .035, STEPS[1][0], STEPS[2][0]), (F - .53, PF - .035, STEPS[2][0], PY)):
        box(b, (s * (PX + .012), (y0 + y1) / 2, (z0 + z1) / 2), (.024, y0 - y1 - .006, z1 - z0), SHADE, .003)            # sides of the platform
    box(b, (s * (PX + .025), (PY + DUTY) / 2, PF - .010), (.05, DUTY - PY, .046), BRONZE, .010)
    box(b, (s * (PX + w) / 2 + s * .025, PY + .012, PF - .014), (w - PX, .05, .046), MATT, .010)            # noqa: F821
    edge_ = [(wall_x(PY + .03, z) + .03, z) for z in np.linspace(LOW_, PF - .03, 9)]                                # the wall before it follows the hull
    edge_ = [(min(x, edge_[min(k + 1, 8)][0]) if k < 1 else x, z - (.012 if k < 1 else 0)) for k, (x, z) in enumerate(edge_)]                # the hull ends here: no point of its own
    edge_ = [q for q in edge_ if q[0] > PX]
    loft(b, [[V((s * x, y, z)) for x, z in [(PX - .05, PF - .03), (PX - .05, edge_[0][1]), *edge_]] for y in (PY + .023, PY + .043)], MATT)            # noqa: F821
    w = wall_x(DUTY + .05, PF - .1)
    box(b, (s * (PX + w) / 2, DUTY + .012, (PF + F) / 2 - .01), (w - PX + .06, .024, PF - F + .02), SHADE, .003)           # the step up to the seat
    box(b, (s * (PX + .28), DUTY + .17, F + .078), (.46, .28, .150), SHADE, .012)
    box(b, (s * (PX + .28), DUTY + .17, F + .156), (.42, .24, .010), kit.WORKDECK, .003)
    box(b, (s * (PX + .28), DUTY + .313, F + .125), (.40, .008, .012), kit.GUIDE, .002)
for k in range(5):                               # below the windows one looks down between these ribs
    y = -4.75 - k * .135
    for s in (1, -1):
        w = min(wall_x(max(min(y + d, DUTY), -5.3), LOW_ + e) for d in (-.05, .05) for e in (-.03, .0)) + .01
        if w > PX + .02:
            box(b, (s * (PX + w) / 2, y, LOW_ - .014), (w - PX, .10, .028), MATT, .006)            # noqa: F821
put(b, "Platform", recalc=False)

# ---------------------------------------------------------------- ceiling: three lanes, and light between them
b = bm_()
for y0, y1 in ((DUTY, -2.05), (-2.05, -1.08), (-1.08, BULK[0]), (BULK[1], 1.1), (1.1, stern(HEAD) - .13)):
    for x0, x1, mat in ((None, -.66, kit.PALE), (-.54, .54, kit.CEIL), (.66, None, kit.PALE)):
        s = bm_()
        fs = deck(s, y0, y1, HEAD, 0, x0, x1, up=False)
        s.normal_update()
        o = sheet_plates(s, {1: fs}, mat, gap=.004, edge=.006, up=.004, deep=.05)
        me_ = bpy.data.meshes.new("tmp")
        o.to_mesh(me_)
        b.from_mesh(me_)
        o.free()
        s.free()
deck(b, DUTY, stern(HEAD) - .10, HEAD + .052, DARK, up=False)
for y in (-2.55, -1.55, -.6, .65, 1.65):
    kit.vent(b, kit.flat_at(T3(-.19, y + .06, HEAD - .006) @ turn(180, "X")), .38, .12, 4)
put(b, "Ceiling", recalc=False, sharp=30)
for name, y0, y1 in (("CabinLights", DUTY + .03, BULK[0] - .03), ("AirlockLights", BULK[1] + .03, stern(HEAD) - .18)):
    b = bm_()
    for s in (1, -1):
        for k in range(2):
            a, c = y0 + (y1 - y0) * k / 2 + .01, y0 + (y1 - y0) * (k + 1) / 2 - .01
            box(b, (s * .60, (a + c) / 2, HEAD + .036), (.10, c - a, .014), kit.LIT, .003)
    put(b, name)

# ---------------------------------------------------------------- walls across: over the pilots, and the bulkhead with the airlock's inner door


def across(y, z0, z1, n=14):
    """The cabin's outline at y between two heights, from starboard foot to port foot over nothing: the walls only."""
    zs = np.linspace(z0, z1, n)
    return [V((wall_x(y, z) + .03, y, z)) for z in zs]


b = bm_()
arc = []
for k in range(41):
    a = math.pi * k / 40
    d = V((math.cos(a), 0, math.sin(a)))
    q = LINER.ray_cast(V((0, DUTY - .02, HEAD - .01)), d)[0]
    arc.append((q if q is not None else V((1.6 * d.x, DUTY, HEAD + .4 * d.z))) + d * .03)
for y, flip in ((DUTY, False),):
    vs = [b.verts.new(V((p.x, y, max(p.z, HEAD - .004)))) for p in arc]
    f = b.faces.new(vs)
    f.normal_update()
    if f.normal.y > 0:
        f.normal_flip()
    f.material_index = MATT            # noqa: F821
bmesh.ops.triangulate(b, faces=b.faces[:])
box(b, (0, DUTY - .012, HEAD - .010), (2 * wall_x(DUTY + .05, HEAD - .02) + .04, .050, .060), BRONZE, .014)
put(b, "Header", recalc=False)
b = bm_()                                        # a frame of the hull where the pilots' part begins
for s in (1, -1):
    sweep(b, kit.smooth([V((s * (min(wall_x(DUTY - .03, z), wall_x(DUTY + .04, z)) + .012), DUTY, z)) for z in np.linspace(F, HEAD, 9)], 3), .040, SHADE, 16)
put(b, "HullFrame")
DW, DH = 1.0, 1.90
b = bm_()
for y, face in ((BULK[0], -1), (BULK[1], 1)):
    side_ = across(y + face * .06, F - .01, HEAD + .01)
    loop = [V((p.x, y, p.z)) for p in side_] + [V((-p.x, y, p.z)) for p in reversed(side_)]
    hole = [V((x, y, F + z)) for x, z in kit.arch(DW, DH, .17, .06)]
    hole = [V((p.x, y, max(p.z, F - .01))) for p in hole]
    # the floor side is open between the door's feet, so wall and doorway make one outline
    pts = side_ and [V((p.x, y, p.z)) for p in side_] + [V((-p.x, y, p.z)) for p in reversed(side_)] + [V((hole[0].x, y, F - .01))] + hole[1:-1] + [V((hole[-1].x, y, F - .01))]
    f = b.faces.new([b.verts.new(p) for p in pts])
    f.normal_update()
    if f.normal.y * face < 0:
        f.normal_flip()
    f.material_index = kit.PEARL
bmesh.ops.triangulate(b, faces=b.faces[:], ngon_method="EAR_CLIP")
put(b, "Bulkhead", recalc=False)
D_ = T3(0, sum(BULK) / 2, F)
kit.door("Door_01", D_, DW, DH, BULK[1] - BULK[0], kind="pressure", parent=inside)
b = bm_()
for y, face in ((BULK[0], -1), (BULK[1], 1)):    # what hangs beside the door, on both sides
    for s in (1, -1):
        m = kit.facing((s * .86, y, F + 1.18), Y * face)
        kit.rounded(b, m @ T3(0, 0, .010), (.060, .90, .022), SHADE, .008, 3)
        kit.rounded(b, m @ T3(0, 0, .0205), (.040, .86, .004), DARK, .001, 1)
    m = kit.facing((face * -1.22, y, F + 1.52), Y * face)
    kit.battery(b, m, .36)
m = kit.facing((1.30, BULK[0], F + .10), -Y)
duty_kit.extinguisher(b, m @ T3(0, .02, .085), .44, .062)
box(b, m @ T3(0, .25, .010), (.17, .50, .018), RED, .005)
put(b, "DoorFittings")
for tag, mat in (("Safe", AIR), ("Unsafe", VACUUM)):            # noqa: F821   whether there is air behind the door
    b = bm_()
    for y, face in ((BULK[0], -1), (BULK[1], 1)):
        for s in (1, -1):
            m = kit.facing((s * .86, y, F + 1.18), Y * face)
            if tag == "Safe":                    # one whole bar for air, three short ones for none: also for who sees no red or green
                kit.rounded(b, m @ T3(0, 0, .0245), (.032, .84, .005), mat, .002, 1)
            else:
                for k in (-1, 0, 1):
                    kit.rounded(b, m @ T3(0, k * .32, .0295), (.032, .16, .005), mat, .002, 1)
    put(b, f"Airlock_01_Light_{tag}")

# ---------------------------------------------------------------- the hatch behind the collar: two halves that fold back against the platforms
for s, t in ((1, "P"), (-1, "S")):
    hinge = V((s * .865, -5.300, CZ))
    h = pivot(f"CollarHatch_{t}", hinge, inside)
    b = bm_()
    half = lambda r: [V((r * math.cos(a), 0, r * math.sin(a))) for a in np.linspace(-math.pi / 2, math.pi / 2, 40)]     # noqa: E731
    f_ = Matrix.Scale(s, 4, X)
    shape = lambda r, y, in_=0: [f_ @ V((max(p.x, .004 + in_) - .865, y, p.z)) for p in half(r)]     # noqa: E731
    loft(b, [shape(.836, .030), shape(.836, -.020), shape(.815, -.032, .014)], HULL2)            # noqa: F821
    loft(b, [shape(.70, .028, .06), shape(.70, .040, .06), shape(.690, .046, .068)], SHADE)
    for z in (-.42, 0, .42):
        box(b, f_ @ T3(-.865 + .36, .046, z), (.56 if z == 0 else .42, .018, .035), HULL2, .006)            # noqa: F821
    if s > 0:                                    # covers the joint between the two
        box(b, f_ @ T3(-.865, .046, 0), (.050, .014, 1.56), SHADE, .004)
    for z in (-.34, .34):                        # hinges and dogs
        rod(b, f_ @ V((0, .010, z - .08)), f_ @ V((0, .010, z + .08)), .022, .022, BRONZE, 18)
    for a in (-60, -25, 25, 60):
        box(b, f_ @ T3(.765 * math.cos(rad(a)) - .865, .042, .765 * math.sin(rad(a))) @ turn(-a, "Y"), (.10, .030, .045), BRONZE, .006)
    duty_kit.grab(b, [f_ @ V(q) for q in ((-.735, .040, -.12), (-.735, .095, -.118), (-.735, .095, .118), (-.735, .040, .12))], .012, BRONZE)
    put(b, h.name + "_Leaf") if False else finish(b, h.name + "_Leaf", h)
    kit.convex(f"Collision_{h.name}", [p for y in (-.03, .05) for p in shape(.83, y)[::5]], h)
    clip("CollarHatch_Open", h, "rotation_euler", [(1, (0, 0, 0)), (36, (0, 0, s * rad(-78)))])

# ---------------------------------------------------------------- the pilots' places
ATLAS = {"flight": (0, 0, 840, 400), "course": (840, 0, 840, 400), "docking": (0, 400, 840, 400), "around": (840, 400, 840, 400), "ship": (0, 800, 840, 400), "keys_helm": (840, 800, 480, 400), "sliders": (1320, 800, 210, 400), "door": (1530, 800, 280, 400)}
sheet_ = os.path.join(tempfile.gettempdir(), "good_errand_glass.jpg")
subprocess.run(["python", "-c", "import sys, json\nfrom PIL import Image\nim = Image.new('RGB', (2048, 2048), (4, 6, 10))\nfor k, (x, y, w, h) in json.loads(sys.argv[2]).items():\n    im.paste(Image.open(sys.argv[3] + '/' + k + '.png').convert('RGB').resize((w, h), Image.LANCZOS), (x, y))\nim.save(sys.argv[1], quality=93)",
                sheet_, json.dumps(ATLAS), os.path.join(HERE, "..", "ui", "instruments")], check=True)
GLASS_ = kit.screen("Pilot", sheet_)
shows = glass.on_sheet(ATLAS, 2048, {k: k for k in ATLAS})
stations = {}


def pane(name, station, m, h, id_):
    """A glass that a game draws on, in a thin dark frame. m: its middle, X to the viewer's right, Y up, Z to the eye."""
    x, y, pw, ph = ATLAS[id_]
    w = h * pw / ph
    b = bm_()
    kit.rounded(b, m @ T3(0, 0, -.014), (w + .018, h + .018, .024), MATT, .007, 3)            # noqa: F821
    lay, drawn = b.loops.layers.uv.verify(), b.faces.layers.int.get("drawn") or b.faces.layers.int.new("drawn")
    f = b.faces.new([b.verts.new(m @ V((u * w / 2, v * h / 2, .0012))) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    f.material_index, f[drawn] = GLASS_, 1
    for l, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        l[lay].uv = (x + u * pw) / 2048, 1 - (y + (1 - v) * ph) / 2048
    put(b, name, recalc=False)
    stations[name] = station


eye_s = lambda s: V((s * EYE.x, EYE.y, EYE.z))     # noqa: E731
ring_at = lambda a, r=1.165, y=-5.24: V((r * math.cos(rad(a)), y, CZ + r * math.sin(rad(a))))     # noqa: E731
ARC = [(42, "flight"), (67, "course")]
for s, who in ((1, "Pilot"), (-1, "Copilot")):
    for k, (a, id_) in enumerate(ARC):
        c_ = ring_at(a if s > 0 else 180 - a)
        pane(f"Glass_{who}_{k + 1}", who, kit.facing(c_, eye_s(s) - c_), .168, id_ if s > 0 or k == 0 else "around")
c_ = ring_at(90)
pane("Glass_Docking", "Docking!", kit.facing(c_, V((0, 1.5, .42))), .192, "docking")
b = bm_()                                        # one thin arch carries all five
sweep(b, [ring_at(a, 1.165, -5.315) for a in np.linspace(22, 158, 60)], .017, MATT, 14)            # noqa: F821
for a in (42, 67, 90, 113, 138):
    sweep(b, [ring_at(a, 1.165, -5.315), ring_at(a, 1.165, -5.262)], .016, MATT, 12)            # noqa: F821
for a in (24, 156):
    p = ring_at(a, 1.165, -5.315)
    sweep(b, [p, p + V((math.copysign(.03, p.x), -.08, 0))], .015, MATT, 12)            # noqa: F821
put(b, "InstrumentArch")


def pilot(b, h):
    """One pilot's place in its own frame: X to port, -Y to the bow, origin on the platform under the seat. b gets what stands still, h what the hands move."""
    r_ = kit.rounded
    r_(b, T3(0, .03, .165), (.26, .34, .33), SHADE, .03, 3)
    r_(b, T3(0, .03, .018), (.40, .62, .034), STEEL, .010)            # noqa: F821
    for x in (-.17, .17):
        r_(b, T3(x, .03, .040), (.035, .70, .020), BRONZE, .004)
    r_(b, T3(0, -.03, .375), (.53, .52, .09), EDGE, .035, 4)
    r_(b, T3(0, -.05, .428), (.38, .46, .085), kit.CLOTH, .036, 4)
    back = T3(0, .235, .42) @ turn(-9, "X")
    r_(b, back @ T3(0, .050, .40), (.54, .075, .84), EDGE, .034, 4)
    r_(b, back @ T3(0, -.005, .31), (.36, .085, .50), kit.CLOTH, .036, 4)
    r_(b, back @ T3(0, -.002, .66), (.40, .080, .17), kit.CLOTH, .034, 4)
    r_(b, back @ T3(0, .062, .91), (.20, .050, .22), EDGE, .020, 3)
    r_(b, back @ T3(0, .012, .93), (.27, .075, .17), kit.CLOTH, .032, 4)
    for s in (1, -1):
        r_(b, T3(s * .215, -.05, .445), (.085, .46, .10), kit.CLOTH, .036, 4)
        r_(b, back @ T3(s * .205, -.030, .33), (.085, .12, .50), kit.CLOTH, .036, 4)
        r_(b, T3(s * .315, .0, .640), (.075, .36, .045), EDGE, .018, 3)
        r_(b, T3(s * .315, .13, .50), (.045, .075, .26), SHADE, .012)
        path = smooth_([back @ V(q) for q in ((s * .085, .055, .79), (s * .088, -.020, .80), (s * .092, -.052, .68), (s * .085, -.055, .40), (s * .050, -.060, .16))], 6)
        loft(b, [[p + V((x, y, 0)) for x, y in ((-.022, 0), (.022, 0), (.022, -.004), (-.022, -.004))] for p in path], DARK)
        loft(b, [[p + V((0, y, z)) for y, z in ((-.022, 0), (.022, 0), (.022, .004), (-.022, .004))] for p in (V((s * .245, .09, .49)), V((s * .15, .09, .505)), V((s * .045, .085, .508)))], DARK)
    revolve(b, [(.036, 0), (.036, .012), (.030, .017), (.020, .014), (0, .015)], [SHADE, BRONZE, RED], T3(0, .078, .535) @ turn(62, "X"), 32, closed=False)
    for s in (1, -1):                            # pedals
        r_(b, T3(s * .115, -.700, .115) @ turn(-32, "X"), (.10, .018, .22), STEEL, .006)            # noqa: F821
        r_(b, T3(s * .115, -.690, .118) @ turn(-32, "X"), (.088, .010, .19), DARK, .003)
        rod(b, (s * .115, -.72, .10), (s * .115, -.78, .02), .014, .014, BRONZE, 14)
    # the stick at the inner hand
    revolve(h, [(.045, 0), (.045, .010), (.034, .022), (.024, .05), (.016, .06)], [BRONZE, DARK, DARK, DARK], T3(-.315, -.125, .662), 24, closed=False)
    sweep(h, smooth_([V(q) for q in ((-.315, -.125, .70), (-.315, -.130, .75), (-.315, -.125, .80), (-.315, -.135, .845))], 5), .019, MATT, 16)            # noqa: F821
    revolve(h, [(.024, -.004), (.024, .012), (.016, .020), (0, .020)], [MATT, STEEL], T3(-.315, -.138, .845) @ turn(18, "X"), 20, closed=False)            # noqa: F821
    kit.ball(h, (-.315, -.150, .866), (.008, .008, .006), RED, 12)


smooth_ = kit.smooth
SEAT = V((EYE.x, EYE.y + glass.AHEAD, PF))
for s, who, n in ((1, "Pilot", 1), (-1, "Copilot", 2)):
    b, h = bm_(), bm_()
    pilot(b, h)
    # the console at the outer hand: throttle, keys and two sliders
    cx = 1.80 - SEAT.x
    kit.rounded(b, T3(cx, -.10, .30), (.30, 1.06, .60), SHADE, .030, 3)
    kit.rounded(b, T3(cx, -.10, .612), (.325, 1.09, .030), MATT, .012, 3)            # noqa: F821
    for q in (-.16, .10):                        # a curved gate with a lever in it
        box(b, T3(cx + .06, q, .629), (.012, .20, .006), DARK, .001)
    for k, x in enumerate((-.055, .055)):
        sweep(h, [V((cx + x, -.02, .62)), V((cx + x, -.06, .70)), V((cx + x, -.07, .735))], .010, STEEL, 12)            # noqa: F821
        kit.rounded(h, T3(cx + x, -.072, .748) @ turn(20, "X"), (.085, .045, .034), MATT if k else BRONZE, .012, 3)            # noqa: F821
    for o, name in ((b, f"Seat_{n:02d}_Place"), (h, f"Seat_{n:02d}_Hands")):
        o.transform(T3(s * SEAT.x, SEAT.y, SEAT.z) @ Matrix.Scale(s, 4, X))
        if s < 0:
            bmesh.ops.reverse_faces(o, faces=o.faces[:])
        put(o, name, recalc=True)
    at0 = V((s * 1.80, SEAT.y - .40, PF + .632))
    for dx, id_ in ((-.052, "keys_helm"), (.092, "sliders")):
        pane(f"Glass_{who}_{id_}", who, T3(*(at0 + V((s * dx, 0, .030)))) @ turn(180, "Z") @ turn(16, "X"), .150, id_)
    empty(f"Seat_{n:02d}", V((s * SEAT.x, SEAT.y, SEAT.z)), -Y, inside)
    kit.solid(f"Collision_Seat_{n:02d}", (s * SEAT.x, SEAT.y + .05, PF + .55), (.56, .60, 1.10), inside)
    kit.solid(f"Collision_Console_{n:02d}", (s * 1.80, SEAT.y - .10, PF + .32), (.32, 1.08, .64), inside)
b = bm_()                                        # what a hand finds over the pilots: rails to climb in by
for s in (1, -1):
    duty_kit.grab(b, [V((s * .66, DUTY - .03, HEAD - .03)), V((s * .66, DUTY - .10, HEAD - .04)), V((s * 1.20, DUTY - .10, HEAD - .04)), V((s * 1.20, DUTY - .03, HEAD - .03))], .014, BRONZE)
put(b, "PilotRails")

# ---------------------------------------------------------------- six seats, which lie flat for two stretchers
SW, PITCH = .655, .68
SY = [-2.44 + PITCH * k for k in range(3)]
XW = min(wall_x(y, F + z) for y in np.linspace(SY[0] - .32, SY[2] + .32, 9) for z in (.45, .8, 1.15, 1.35, 1.7)) - .012
XW = min(XW, 1.77)
print("CABIN seats' wall at", round(XW, 2))
for s in (1, -1):
    b = bm_()
    W_ = lambda y: kit.facing((s * XW, y, F), V((-s, 0, 0)))     # noqa: E731   X to the right of whoever faces the wall, Y up, Z to the aisle
    mid = W_(SY[1])
    for y in (.14, .40):
        box(b, mid @ T3(0, y, .030), (3 * PITCH + .04, .060, .050), STEEL, .010)            # noqa: F821
    box(b, mid @ T3(0, .74, .0), (3 * PITCH + .04, 1.32, .020), SHADE, .006)
    fill = [wall_x(y, F + .1) for y in SY]
    for e in (-1, 1):                            # ends of the bank, out to the wall behind it
        box(b, mid @ T3(e * (1.5 * PITCH + .03), .72, -.06), (.030, 1.40, .24), SHADE, .008)
    box(b, mid @ T3(0, 1.425, -.06), (3 * PITCH + .08, .030, .24), SHADE, .008)
    for y in SY:
        m = W_(y)
        kit.rounded(b, m @ T3(0, 1.27, .045), (.34, .17, .085), kit.CLOTH, .032, 4)           # head
        for dx in (-.27, .27):
            box(b, m @ T3(dx, .14, .035), (.05, .10, .07), BRONZE, .006)
    # over the heads: blankets, water, and a medic's kit that stands out
    for k, y in enumerate(SY):
        m = W_(y)
        d_ = .24
        kit.rounded(b, m @ T3(0, 1.69, d_ / 2), (PITCH - .012, .44, d_), HULL2 if k != 1 else PEARL, .016, 3)            # noqa: F821
        kit.rounded(b, m @ T3(0, 1.69, d_ + .004), (PITCH - .07, .38, .014), PALE, .006, 2)
        kit.pull(b, m @ T3(0, 1.545, d_ + .011), .16)
        if k == 1:
            kit.rounded(b, m @ T3(0, 1.72, d_ + .012), (.17, .050, .006), AID, .002, 1)
            kit.rounded(b, m @ T3(0, 1.72, d_ + .0125), (.050, .17, .006), AID, .002, 1)
    duty_kit.grab(b, [mid @ V(q) for q in ((-.95, 1.44, .235), (-.95, 1.44, .30), (.95, 1.44, .30), (.95, 1.44, .235))], .014, BRONZE)
    put(b, f"SeatBank_{'P' if s > 0 else 'S'}")
    for k, y in enumerate(SY):
        n = 3 + k + (0 if s > 0 else 3)
        m = W_(y)
        base = m.to_quaternion()
        pan = pivot(f"Seat_{n:02d}_Pan", m @ V((0, .395, .095)), inside)
        pan.rotation_mode = "QUATERNION"
        pan.rotation_quaternion = base
        b = bm_()
        kit.rounded(b, T3(0, -.010, .225), (SW - .02, .045, .44), EDGE, .018, 3)
        kit.rounded(b, T3(0, .028, .225), (SW - .05, .060, .41), kit.CLOTH, .026, 4)
        for dx in (-.25, .25):
            sweep(b, [V((dx, -.03, .36)), V((dx, -.10, .16)), V((dx, -.17, .012))], .012, BRONZE, 14)
            rod(b, (dx - .03, 0, 0), (dx + .03, 0, 0), .020, .020, STEEL, 16)            # noqa: F821
        finish(b, pan.name + "_Mesh", pan)
        kit.solid(f"Collision_Seat_{n:02d}", (0, 0, .22), (SW, .10, .46), pan)
        up = (base @ Quaternion(X, rad(-88)))
        up.make_compatible(base)
        clip(f"Seat_{n:02d}_Fold", pan, "rotation_quaternion", [(1, tuple(base)), (24, tuple(up))])
        bk = pivot(f"Seat_{n:02d}_Back", m @ V((0, .505, .078)), inside)
        bk.rotation_mode = "QUATERNION"
        bk.rotation_quaternion = base
        b = bm_()
        kit.rounded(b, T3(0, .31, 0), (SW, .60, .030), EDGE, .012, 3)
        kit.rounded(b, T3(0, .30, .026), (SW - .10, .54, .040), kit.CLOTH, .018, 4)           # one side to lean on
        kit.rounded(b, T3(0, .31, -.030), (SW - .008, .59, .040), kit.SOFT, .016, 4)           # the other to lie on
        for dx in (-1, 1):
            loft(b, [[V((dx * x + u, y, z)) for u, z in ((-.019, .046), (.019, .046), (.019, .050), (-.019, .050))] for x, y in ((.085, .585), (.095, .40), (.11, .22), (.13, .06))], DARK)
        revolve(b, [(.030, .045), (.030, .056), (.022, .060), (0, .060)], [BRONZE, RED, RED], T3(0, .085, 0), 28, closed=False)
        finish(b, bk.name + "_Mesh", bk)
        flat_ = base @ Quaternion(X, rad(90))
        flat_.make_compatible(base)
        clip(f"Stretcher_{1 if s > 0 else 2:02d}_Open", bk, "rotation_quaternion", [(1, tuple(base)), (8 + 6 * k, tuple(base)), (30 + 6 * k, tuple(flat_))])
        empty(f"Seat_{n:02d}", m @ V((0, 0, .34)), V((-s, 0, 0)), inside)
    rail = pivot(f"Stretcher_{1 if s > 0 else 2:02d}_Rail", mid @ V((0, .345, .525)), inside)           # comes up so that nobody rolls out
    b = bm_()
    for e in (-1, 1):
        rod(b, (0, e * .88, 0), (0, e * .88, .02), .012, .012, STEEL, 12)            # noqa: F821
    sweep(b, smooth_([V(q) for q in ((0, -.88, 0), (0, -.88, .06), (0, .88, .06), (0, .88, 0))], 6), .012, BRONZE, 14)
    finish(b, rail.name + "_Mesh", rail)
    clip(f"Stretcher_{1 if s > 0 else 2:02d}_Open", rail, "location", [(1, tuple(rail.location)), (34, tuple(rail.location)), (54, tuple(rail.location + V((-s * .215, 0, .245))))])
    empty(f"Bed_{1 if s > 0 else 2:02d}", mid @ V((0, .553, .39)), Y, inside)
    kit.solid(f"Collision_SeatBank_{'P' if s > 0 else 'S'}", (s * (XW + .06), SY[1], F + .75), (.30, 3 * PITCH + .08, 1.5), inside)
    kit.solid(f"Collision_Bins_{'P' if s > 0 else 'S'}", (s * (XW - .10), SY[1], F + 1.70), (.28, 3 * PITCH, .46), inside)
empty("Stand_01", (0, -2.75, F), -Y, inside)
empty("Stand_02", (0, -1.05, F), -Y, inside)
empty("Stand_03", (.55, 1.55, F), Y, inside)
empty("Interact_Collar", (0, -4.62, LOW_), -Y, inside)

# ================================================================ the airlock: two suits, and what a rescue takes along
import suit_locker  # noqa: E402
ORANGE = kit.add(kit.material("Safety orange", (.62, .17, .012), 0, .42))
suit_locker.ORANGE = ORANGE
me_suit = suit_locker.suit()
TALL_, SINK = 2.11, .08
KX = min(1.48, min(wall_x(y, F + z) for y in (.14, .6, 1.16) for z in (.1, .5, 1.0, 1.5, 1.95)) - .01)
KY = .66
print("AIRLOCK lockers' wall at", round(KX, 2), "front at", round(KX - suit_locker.DEEP, 2))
cases = kit.again("LockerCase", lambda b: suit_locker.case(b, TALL_))
for n, s in ((1, 1), (2, -1)):
    FR = Matrix((V((0, -s, 0)), V((s, 0, 0)), Z)).transposed().to_4x4()
    top = pivot(f"Locker_{n:02d}", (s * KX, KY, F - SINK), inside, FR.to_euler())
    kit.place(f"Locker_{n:02d}_Case", cases, Matrix(), top)
    hang = kit.place(f"Locker_{n:02d}_Suit", me_suit, T3(0, -.375, .155), top)
    hang["states"] = ["there", "gone"]
    kit.block(f"Collision_Locker_{n:02d}", T3(0, -suit_locker.DEEP / 2 + .05, TALL_ / 2), (suit_locker.WIDE, suit_locker.DEEP - .10, TALL_), top)
    for e, tag in ((1, "P"), (-1, "S")):
        p = pivot(f"Locker_{n:02d}_Door_{tag}", (e * (suit_locker.WIDE / 2 - .002), -suit_locker.DEEP - .003, .095), top)
        b = bm_()
        suit_locker.door(b, e, str(n), TALL_)
        finish(b, p.name + "_Leaf", p)
        kit.block(f"Collision_{p.name}", T3(-e * suit_locker.WIDE / 4, -.02, TALL_ / 2), (suit_locker.WIDE / 2, .05, TALL_ - .1), p)
        clip(f"Locker_{n:02d}_Open", p, "rotation_euler", [(1, (0, 0, 0)), (28, (0, 0, e * 1.66))])
    empty(f"Interact_Locker_{n:02d}", (0, -1.0, SINK), (0, -1, 0), top)
    b = bm_()                                    # closes the gap between the locker and the slanted wall
    for y in (KY - .54, KY + .54):
        box(b, (s * (KX + .12), y, F + 1.0), (.30, .020, 2.06), SHADE, .004)
    put(b, f"Locker_{n:02d}_Sides")
b = bm_()
BY = 1.66                                        # farther aft: breathing masks to port, and the goods to starboard
bx = min(wall_x(BY + d, F + z) for d in (-.3, .3) for z in (.1, .8, 1.6)) - .005
duty_kit.locker(b, kit.facing((bx, BY, F), -X))
kit.solid("Collision_Masks", (bx - .17, BY, F + .8), (.34, .58, 1.6), inside)
R_ = kit.facing((-bx, BY, F), X)
for dx in (-.29, .29):
    for z in (.03, .42):
        rod(b, R_ @ V((dx, 0, z)), R_ @ V((dx, 1.58, z)), .016, .016, STEEL, 16)            # noqa: F821
for y in (.10, .62, 1.10, 1.56):
    box(b, R_ @ T3(0, y, .225), (.62, .022, .42), EDGE, .006)
    sweep(b, [R_ @ V((-.29, y + .09, .43)), R_ @ V((.29, y + .09, .43))], .008, BRONZE, 12)
for k in range(3):                               # water
    revolve(b, [(0, .0), (.080, .0), (.088, .010), (.088, .30), (.070, .34), (.030, .35), (.030, .385), (0, .385)], [kit.TEAL, kit.TEAL, kit.TEAL, kit.TEAL, kit.TEAL, BRONZE], R_ @ T3(-.19 + .19 * k, .112, .22) @ turn(-90, "X"), 32, closed=False)
for k in range(4):                               # blankets, rolled
    c = R_ @ T3(-.215 + .143 * k, .70, .05)
    revolve(b, [(0, 0), (.055, .0), (.066, .012), (.066, .33), (.055, .342), (0, .342)], kit.BLANKET, c, 24, closed=False)
    revolve(b, [(.067, .08), (.069, .082), (.069, .10), (.067, .102)], DARK, c, 24, closed=False)
    revolve(b, [(.067, .24), (.069, .242), (.069, .26), (.067, .262)], DARK, c, 24, closed=False)
m = R_ @ T3(0, 1.26, .21)                        # the medic's kit
kit.rounded(b, m, (.50, .28, .30), PEARL, .030, 4)
kit.rounded(b, m @ T3(0, 0, .1505), (.15, .045, .006), AID, .002, 1)
kit.rounded(b, m @ T3(0, 0, .1510), (.045, .15, .006), AID, .002, 1)
duty_kit.grab(b, [m @ V(q) for q in ((-.10, .138, 0), (-.095, .185, 0), (.095, .185, 0), (.10, .138, 0))], .010, DARK)
put(b, "RescueGoods")
kit.solid("Collision_Goods", tuple(R_ @ V((0, .8, .22))), (.46, .64, 1.6), inside)
b = bm_()
for s in (1, -1):                                # rails at the ramp, and a light that waits for a power loss
    q = lambda x, z: V((s * x, stern(z) - .165, z))     # noqa: E731
    duty_kit.grab(b, [q(1.16, F + .72), q(1.16, F + .72) - n_ * .065, q(1.13, F + 1.55) - n_ * .065, q(1.13, F + 1.55)], .015, BRONZE)
m = kit.facing((-1.34, stern(.1) - .168, .1), -n_, up=V((0, -.30, 1)))
kit.battery(b, m @ T3(0, .28, 0), .30)
put(b, "RampFittings")
pane("Glass_Ramp", "Door_Ramp!", kit.facing((1.36, stern(.12) - .190, .12), -n_, up=V((0, -.30, 1))), .22, "door")
empty("Interact_Ramp", (.95, 1.95, F), Y, inside)
empty("Entry_01", (0, 1.7, F), -Y, inside)
b = bm_()                                        # the inside of the stern, which the hull's color would leave bare
for s in (1, -1):
    for z0, z1 in ((-1.06, -.45), (-.43, .36), (.38, .92)):
        xs = [(1.08, z0), (wall_x(stern(z0) - .2, z0) + .02, z0), (wall_x(stern(z1) - .2, z1) + .02, z1), (1.08, z1)]
        f = [V((s * x, stern(z), z)) - n_ * .161 for x, z in (xs if s > 0 else xs[::-1])]
        o = bm_()
        fc = o.faces.new([o.verts.new(p) for p in f])
        fc.normal_update()
        if fc.normal.y > 0:
            fc.normal_flip()
        o.normal_update()
        r_ = sheet_plates(o, {1: [fc]}, kit.BLUE if z0 < -1 else kit.PALE, gap=.004, edge=.006, up=.014, deep=.02)
        me_ = bpy.data.meshes.new("tmp")
        r_.to_mesh(me_)
        b.from_mesh(me_)
        r_.free()
        o.free()
put(b, "SternLining", recalc=False)

# ================================================================ what one bumps into
OUTLINE = tree_of(mirrored(skin()))
skin_x = lambda y, z: (lambda q: q[0].x if q[0] is not None else None)(OUTLINE.ray_cast(V((9, y, z)), -X))     # noqa: E731
count_ = 0


def lump(points, what="Hull", parent=None):
    global count_
    count_ += 1
    kit.convex(f"Collision_{what}_{count_:02d}", points, parent)


for y0, y1 in ((-5.40, -4.45), (-4.45, DUTY), (DUTY, -1.6), (-1.6, 0), (0, 1.3), (1.3, 2.62)):
    for z0, z1 in ((LOW_ if y0 < -4.4 else F, -.15), (-.15, HEAD + .02)):
        for s in (1, -1):
            pts = []
            for y in (y0, y1):
                for z in (z0, z1):
                    a, c = min(wall_x(max(y, -5.35), z), 2.2) + .0, skin_x(y, z)
                    c = max(c or 0, a + .05)
                    pts += [V((s * a, y, z)), V((s * c, y, z))]
            lump(pts, "Side")
for y0, y1, z in ((-5.35, STEPS[2][0], LOW_), (STEPS[2][0], STEPS[1][0], STEPS[1][1]), (STEPS[1][0], STEPS[0][0], STEPS[0][1]), (STEPS[0][0], DUTY, F), (DUTY, 0, F), (0, stern(F) - .03, F)):
    w = 1.9 if y0 >= DUTY - .01 else PX + .02
    lump([V((s * x, y, h)) for s in (1, -1) for y in (y0, y1) for x, h in ((w, z), (w, z - .09), (1.2 if w > 1.5 else w, min(z - .10, -1.55)))], "Floor")
for s in (1, -1):
    lump([V((s * x, y, z)) for x in (PX, 2.0) for y in (PY, DUTY) for z in (PF, PF - .30)], "Platform")
    lump([V((s * x, y, z)) for x in (PX + .05, PX + .51) for y in (DUTY + .03, DUTY + .31) for z in (F, F + .155)], "Step")
    lump([V((s * x, y, z)) for x in (.60, 1.95) for y in BULK for z in (F, HEAD)], "Bulkhead")
    lump([V((s * x, stern(z) - d, z)) for x in (DOOR[0], 2.0) for z in (-1.5, HEAD + .1) for d in (0, .17)], "Stern")
for y0, y1 in ((DUTY, -1.2), (-1.2, .6), (.6, 2.1), (2.1, TAIL)):
    pts = []
    for y in (y0, y1):
        q = at(y)
        pts += [V((s * x, y, z)) for s in (1, -1) for x, z in ((1.6, max(HEAD, UNDER if y > 2 else 0) + .02), (q[6], q[7]), (q[8], q[9]))]
    lump(pts, "Roof")
for y0, y1 in ((-5.55, -4.6), (-4.6, DUTY)):
    for a0, a1 in ((52, 78), (78, 102), (102, 128)):
        pts = []
        for y in (y0, y1):
            for a in (a0, a1):
                d = V((math.cos(rad(a)), 0, math.sin(rad(a))))
                q = OUTLINE.ray_cast(V((0, y, CZ)), d)[0]
                pts += [q, q - d * .12]
        lump(pts, "Roof")
for k in range(10):
    aa = [math.tau * (k + d) / 10 for d in (0, .5, 1)]
    lump([V((r * math.cos(a), y, CZ + r * math.sin(a))) for a in aa for r in (.80 / math.cos(math.pi / 20), 1.30) for y in (-6.02, -5.34)], "Collar")
for s in (1, -1):
    lump([p if s > 0 else V((-p.x, p.y, p.z)) for y in (-1.45, .3, 1.3, 3.05) for p in engine_ring(y)[::4]], "Engine")
    lump([V((s * x, y, z)) for x in (1.08, 1.49) for y in (-5.5, -4.5) for z in (-1.88, -1.50)], "Chin")
lump([V((r * math.cos(a), y, DZ + r * math.sin(a))) for a in np.linspace(0, math.tau, 13)[:-1] for y, r in ((CY, .9), (END + .06, .9))], "Coils")
kit.convex("Collision_Ramp", [RF @ V((x, y, z)) for x in (-W2, W2) for y in (.0, RL) for z in (0, RT)], ramp)
kit.convex("Collision_Ramp_Lip", [RF @ V((x, -y, -z)) for x in (-.9, .9) for y in (.0, LL) for z in (0, LT)], lip)
for nm in ARMS:
    me_ = ARMS[nm]["ob"].data
    kit.convex(f"Collision_{nm}", [v.co.copy() for v in me_.vertices][::7], ARMS[nm]["ob"])
kit.hidden(kit.solid("Trigger_Ramp", (0, 7.6, G + 1.1), (2.6, 2.4, 2.2)))

empty("Port_01", (0, -6.03, CZ), (0, -1, 0))     # the collar in the nose, the one way in besides the ramp

# ================================================================ petals and engines move
for nm in ARMS:
    ob, arm = ARMS[nm]["ob"], ARMS[nm]["arm"]
    ps, qs, rs = [], [], []
    for k in range(25):
        petal_pose(nm, k / 24)
        q, r_ = ob.rotation_quaternion.copy(), arm.rotation_quaternion.copy()
        if k:
            q.make_compatible(qs[-1])
            r_.make_compatible(rs[-1])
        ps.append(ob.location.copy())
        qs.append(q)
        rs.append(r_)
    f = [1 + round(3.2 * k) for k in range(25)]
    move(nm + "_Close", ob, f, location=[tuple(v) for v in ps], rotation_quaternion=[tuple(v) for v in qs])
    move(nm + "_Close", arm, f, rotation_quaternion=[tuple(v) for v in rs])
for n in (1, 2):
    e = bpy.data.objects[f"EngineLight_{n:02d}"]
    clip("Drive_Ignite", e, "scale", [(1, (1, 1, 1)), (15, (1.02, 1, 1.02)), (28, (1, 1, 1))])
kit.CLIPS["Hatch_Open"] = kit.CLIPS.pop("Hatch_Open")      # the file shows every part as its last clip here begins, and the ramp is shut

# ================================================================ glass and lamps
kit.tidy(root)
glass.part(root, {k: v for k, v in stations.items()}, shows, "Display Pilot")
lamps = room_lamps.Lamps(inside)
for name, area, watts in (("CabinLights", "Cabin", 85), ("AirlockLights", "Airlock", 75)):
    lamps.add(area, [p for p in room_lamps.glowing(name, "Cabin light") if p.area > .02], watts, alert="dim", toward=-Z)
for n in (1, 2):
    for p in [p for p in room_lamps.glowing(f"Locker_{n:02d}_Case", "Cabin light") if p.area > .02][:2]:
        lamps.add("Locker", p, 3, toward=V((-.8 if n == 1 else .8, KY - p.middle[1], 0)), alert="dim", parent=bpy.data.objects[f"Locker_{n:02d}"], cone=150)
guide = [p for p in room_lamps.glowing("Floor", "Guide line") if p.area > .01]
lamps.add("Aisle", guide, 5, color=(.45, .65, 1), power_loss="dim")
lamps.add("Steps", [p for p in room_lamps.glowing("Aisle", "Guide line") if p.area > .004], 2, color=(.45, .65, 1), power_loss="dim")
glow = [o for o in root.children_recursive if o.name.startswith("Screen_")]
for who in ("Pilot", "Copilot"):                  # the glasses are what lights the pilots
    lamps.add(f"Glass_{who}", [room_lamps.joined(room_lamps.glowing(o.name, "Display Pilot")) for o in glow if o.name.startswith(f"Screen_{who}_")][:2], 1.6, color=(.55, .75, 1), shape="panel", surface=f"Screen_{who}_*/Display Pilot")
ready = [p for name in ("DoorFittings", "RampFittings") for p in room_lamps.glowing(name, "Emergency light") if p.area > .004]
lamps.add("Emergency", ready, 14 * len(ready), color=(.70, .84, 1), normal="off", alert="off", power_loss="on")
lamps.root = root
lamps.add("Landing", [p for p in room_lamps.glowing("ChinPods", "Landing light") if p.area > .005], 300, shape="disc", cone=70, normal="off", alert="off", power_loss="off", toward=V((0, -.45, -1)), parent=root)
lamps.report()

# ================================================================ the files
count = lambda top, skip=(): sum(len(p.vertices) - 2 for o in [top, *top.children_recursive] if o.type == "MESH" and not o.name.startswith(("Collision", "Trigger")) for p in o.data.polygons)     # noqa: E731
print("TRIANGLES inside", count(inside), "outside", count(root) - count(inside))
if __name__ == "__main__":                       # build_shuttle_sections.py takes it from here instead
    kit.export(root, os.path.join(OUT, "good_errand.glb"))
