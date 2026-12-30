"""Builds the Open Horizon's effect models: effects/beam, torpedo, tractor_beam
and shield (.glb), checks firing paths and shield clearance, and renders 21.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_effects.py [-- options, see kit.py]
Needs open_horizon.glb: the shield is shaped from the finished hull.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *  # noqa: F403

reset()
os.makedirs(os.path.join(HERE, "effects"), exist_ok=True)
SOFT1 = len(MATS)
MATS.append(material("Amber beam glow", (1, .30, .0), glow=1.6, alpha=.34))
MATS.append(material("Amber beam haze", (1, .24, .0), glow=1.2, alpha=.10))
CORE = len(MATS)
MATS.append(material("Amber beam core", (1, .50, .08), glow=2.6))
tops = {}

# ---------------------------------------------------------------- lance beam, 1 m along -Y
tops["beam"] = top = empty("Beam")
bm = bmesh.new()
for r, mat, n in ((.10, CORE, 10), (.21, SOFT1, 14), (.42, SOFT1 + 1, 18)):
    rod(bm, (0, 0, 0), (0, -1, 0), r, mat, n)
soften(finish(bm, "BeamBody", top), 60)

# ---------------------------------------------------------------- herald torpedo, 3.6 m long, 0.98 m across; the bore is 1.12 m
tops["torpedo"] = top = empty("HeraldTorpedo")
bm = bmesh.new()
turned(bm, (0, 1.8, 0), (0, -1.8, 0), ((.10, .30), (.14, .40), (.20, .46), (.62, .46), (.64, .43), (.66, .43), (.68, .46), (.84, .42), (.93, .27), (.94, .24)), WHITE, 20)
turned(bm, (0, -1.56, 0), (0, -1.80, 0), ((0, .25), (.4, .21), (.8, .12), (1, .03)), DARK, 16)          # seeker window
ring(bm, (0, -.55, 0), (0, -1, 0), ((-.02, .425), (.09, .425), (.09, .455), (-.02, .455)), GOLD, 20)
for y in (-.95, .55):
    ring(bm, (0, y, 0), (0, -1, 0), ((-.05, .43), (.05, .43), (.05, .463), (-.05, .463)), TAN, 20)
ring(bm, (0, 1.44, 0), (0, 1, 0), ((0, .20), (0, .32), (.36, .36), (.36, .32), (.1, .20)), SHELL, 20)   # drive bell
turned(bm, (0, 1.42, 0), (0, 1.62, 0), ((0, .20), (1, .27)), DRIVE, 16)
for i in range(4):                                                   # steering ports and a cable run on each quarter
    a = rad(45 + 90 * i)
    d = Vector((math.cos(a), 0, math.sin(a)))
    for y in (-1.05, 1.0):
        rod(bm, Vector((0, y, 0)) + d * .40, Vector((0, y, 0)) + d * .49, .07, DARK, 6)
    beam(bm, Vector((0, -.35, 0)) + d * .45, Vector((0, .85, 0)) + d * .45, .10, .06, SHELL, d)
soften(finish(bm, "TorpedoBody", top), 32)
aim_marker("Exhaust", top, (0, 1.8, 0), (0, 1, 0))

# ---------------------------------------------------------------- tractor beam, 1 m along -Y, widening
tops["tractor_beam"] = top = empty("TractorBeam")
gy, gx = np.meshgrid(np.linspace(0, 1, 256, endpoint=False), np.linspace(0, 1, 256, endpoint=False), indexing="ij")
bands = np.clip(np.sin(2 * np.pi * (3 * gy + .06 * np.sin(4 * np.pi * gx))), 0, 1) ** 2
PULL = energy("Tractor light", (.05 + .30 * bands) * (.80 + .20 * np.sin(6 * np.pi * gx)), 1.3)
bm = bmesh.new()
uv = bm.loops.layers.uv.new("UVMap")
for r0, r1 in ((1.25, 2.3), (.80, 1.5), (.35, .7)):
    n, rows = 28, []
    for i in range(5):
        u = i / 4
        rows.append([bm.verts.new((math.cos(2 * math.pi * k / n) * (r0 + (r1 - r0) * u), -u, math.sin(2 * math.pi * k / n) * (r0 + (r1 - r0) * u))) for k in range(n)])
    for i in range(4):
        for k in range(n):
            f = bm.faces.new((rows[i][k], rows[i + 1][k], rows[i + 1][(k + 1) % n], rows[i][(k + 1) % n]))
            f.material_index, f.smooth = PULL, True
            for loop, (a, b) in zip(f.loops, ((k, i), (k, i + 1), (k + 1, i + 1), (k + 1, i))):
                loop[uv].uv = (a / n * 2, b / 4)
finish(bm, "TractorLight", top)["keep_uv"] = True

# ---------------------------------------------------------------- shield: the hull's own surface, rolled out a few metres
WORKING = ("Weapons_Deploy", "BayDoor_Open", "Airlock_01_Open", "Airlock_02_Open", "FTL_Charge", "Drive_Ignite")
_, ship = bring("open_horizon", held=WORKING)
hull = [o for n, o in ship.items() if o.type == "MESH" and not is_helper(o) and not n.startswith("BayField")]
STEP, Y0, NYG, NXG = .5, -80.0, 312, 81                              # height field over y and |x|, mirrored
big, small = [], []
for ob in hull:
    fine = ob.name.startswith(("Antennas", "SurveyHead", "HarborLance", "Spacewalk", "BayDoor", "AirlockDoor"))
    me, m = ob.data, np.array(ob.matrix_world)
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
    ed = np.empty(len(me.edges) * 2, int)
    me.edges.foreach_get("vertices", ed)
    a, b = co[ed[::2]], co[ed[1::2]]
    n = np.maximum(np.linalg.norm(b - a, axis=1).astype(int), 1)     # points along every edge, a metre apart or less
    for c in np.unique(n):
        for i in range(c + 1):
            (small if fine else big).append((a[n == c] * (c - i) + b[n == c] * i) / c)
big, small = (np.unique(np.round(np.concatenate(p), 1), axis=0) for p in (big, small))
top_z, low_z = np.full((NYG, NXG), -99.0), np.full((NYG, NXG), 99.0)
wide = np.zeros(NYG)
for pts, r in ((big, 4.6), (small, 2.2)):
    ax, ay, az = np.abs(pts[:, 0]), pts[:, 1], pts[:, 2]
    iy, ix, n = np.round((ay - Y0) / STEP).astype(int), np.round(ax / STEP).astype(int), int(r / STEP) + 1
    for dy in range(-n, n + 1):
        gyy = (iy + dy) * STEP + Y0 - ay
        ok = np.abs(gyy) < r
        np.maximum.at(wide, (iy + dy)[ok], (ax + np.sqrt(np.maximum(r * r - gyy ** 2, 0)))[ok])
        for dx in range(-n, n + 1):
            jx = np.abs(ix + dx)
            d2 = gyy ** 2 + ((ix + dx) * STEP - ax) ** 2
            ok = (d2 < r * r) & (jx < NXG)
            h = np.sqrt(np.maximum(r * r - d2, 0))
            np.maximum.at(top_z, ((iy + dy)[ok], jx[ok]), (az + h)[ok])
            np.minimum.at(low_z, ((iy + dy)[ok], jx[ok]), (az - h)[ok])
MID = ([0, 8, 22, 40], [3, 0, -3, -3])
midz = np.interp(np.arange(NXG) * STEP, *MID)[None, :]


def settle(h, sx, sy, rounds=60):
    """Limits the slope, so the skin sweeps across gaps instead of dropping into them."""
    for _ in range(rounds):
        h[1:] = np.maximum(h[1:], h[:-1] - sy * STEP)
        h[:-1] = np.maximum(h[:-1], h[1:] - sy * STEP)
        h[:, 1:] = np.maximum(h[:, 1:], h[:, :-1] - sx * STEP)
        h[:, :-1] = np.maximum(h[:, :-1], h[:, 1:] - sx * STEP)
    return h


def blur(h, n):
    for _ in range(n):
        p = np.pad(h, 1, mode="edge")
        p[:, 0] = p[:, 2]
        h = (p[1:-1, 1:-1] * 2 + p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 6
    return h


top_z = blur(settle(np.maximum(top_z, midz + .8), .9, .7), 6) + .45
low_z = -blur(settle(-np.minimum(low_z, midz - .8), .9, .7), 6) - .45
wide = settle(np.repeat(wide[:, None], 2, 1), 0, 1.5)[:, 0]
wide = np.convolve(np.pad(wide, 9, mode="edge"), np.hanning(21)[1:-1] / np.hanning(21).sum(), "valid") + .8       # soft shoulders in plan
S0, S1 = -70.6, 62.6


def field(h, x, y):
    fy, fx = (y - Y0) / STEP, min(abs(x) / STEP, NXG - 1.001)
    i, j = int(fy), int(fx)
    u, v = fy - i, fx - j
    return (h[i, j] * (1 - v) + h[i, j + 1] * v) * (1 - u) + (h[i + 1, j] * (1 - v) + h[i + 1, j + 1] * v) * u


def shell(y, k, n):
    """Point k of n around the section at y; 0 is the port rim and n / 2 the starboard rim."""
    y = min(max(y, S0 + .001), S1 - .001)
    a = 2 * math.pi * k / n
    cap = math.sqrt(max(1 - max((S0 + 7 - y) / 7, (y - S1 + 6) / 6, 0) ** 2, 0))
    w = (np.interp(y, Y0 + STEP * np.arange(NYG), wide) + .5) * cap
    x = w * math.copysign(abs(math.cos(a)) ** .85, math.cos(a))
    mid = float(np.interp(abs(x), *MID))
    if abs(math.sin(a)) < 1e-9:
        return Vector((x, y, mid))
    round_off = max(1 - (abs(x) / max(w, 1e-6)) ** 10, 0) ** .5 * cap ** .6
    return Vector((x, y, mid + (field(top_z if a < math.pi else low_z, x, y) - mid) * round_off))


AROUND, ALONG = 40, 30
tops["shield"] = top = empty("Shield")
FLOW = energy("Shield veils", .008 + .21 * veils(1024, 1024, 21, 3, .20) ** 1.25, 1.35)
gy, gx = np.meshgrid(np.linspace(-1, 1, 64), np.linspace(0, 1, 256), indexing="ij")
EDGE = energy("Shield rim", .34 * np.exp(-(np.abs(gy) / .24) ** 1.3) * np.clip((1 - np.abs(gy)) * 4, 0, 1), 1.5)
b, e = bmesh.new(), bmesh.new()
uvb, uve = b.loops.layers.uv.new("UVMap"), e.loops.layers.uv.new("UVMap")
rows, rims = [], []
for i in range(ALONG + 1):
    t = i / ALONG
    y = S0 + (S1 - S0) * (.45 * (1 - math.cos(math.pi * t)) / 2 + .55 * t)
    rows.append([b.verts.new(shell(y, k, AROUND)) for k in range(AROUND)])
    rims.append([[e.verts.new(shell(y, (c + j) % (AROUND * 2), AROUND * 2) * 1.002) for j in range(-2, 3)] for c in (0, AROUND)])
for i in range(ALONG):
    for k in range(AROUND):
        f = b.faces.new((rows[i][k], rows[i + 1][k], rows[i + 1][(k + 1) % AROUND], rows[i][(k + 1) % AROUND]))
        f.material_index, f.smooth = FLOW, True
        for loop, (u, v) in zip(f.loops, ((k, i), (k, i + 1), (k + 1, i + 1), (k + 1, i))):
            loop[uvb].uv = (v / ALONG * 2, u / AROUND * 2)
    for c in (0, 1):
        for j in range(4):
            r0, r1 = rims[i][c], rims[i + 1][c]
            f = e.faces.new((r0[j], r1[j], r1[j + 1], r0[j + 1]))
            f.material_index, f.smooth = EDGE, True
            for loop, (u, v) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                loop[uve].uv = (u / ALONG, v / 4)
for end in (rows[0], rows[-1]):                                      # close bow and stern
    b.faces.new(end).material_index = FLOW
bmesh.ops.recalc_face_normals(b, faces=b.faces)
flow, rim = finish(b, "ShieldFlow", top), finish(e, "ShieldEdge", top)
flow["keep_uv"] = rim["keep_uv"] = True

for name, top in tops.items():
    unwrap(top.children_recursive)
    export("effects/" + name, top)
    report(top, name)

# ---------------------------------------------------------------- checks: shield clearance and firing paths
skin, _ = solid([flow])
_, points = solid(hull)
gaps = []
for p in points:
    at, n, _, d = skin.find_nearest(p)
    gaps.append(d if (p - at).dot(n) < 0 else -d)
main_tree, _ = solid([o for o in hull if o.name.startswith(("Hull_", "Dorsal", "BridgeFairing", "GardenArmor", "CraftBay", "LatticeDeck"))])
far = [main_tree.find_nearest(v.co)[3] for v in flow.data.vertices]
print(f"CHECK shield: least clearance {min(gaps):.2f} m ({'OK' if min(gaps) > .3 else 'FAILS'}), stands off the main surfaces "
      f"{np.percentile(far, 5):.1f} to {np.percentile(far, 95):.1f} m, median {np.median(far):.1f} m")
AIM = Vector((.42, -1, 0)).normalized()                              # a target off the port bow
for n in range(1, 9):
    ob = ship[f"HarborLance_{n:02d}"]
    ob.matrix_world = T(ob.matrix_world.translation) @ Matrix.Rotation(math.atan2(AIM.x, -AIM.y), 4, "Z")
bpy.context.view_layer.update()
hull_tree, _ = solid(hull)
shots = []
for n in (1, 3):
    p = ship[f"Muzzle_{n:02d}"].matrix_world.translation.copy()
    hits = [hull_tree.ray_cast(p + AIM * .1 + Vector(o), AIM, 400)[0] for o in ((0, 0, .4), (0, 0, -.4), (.3, .2, 0), (0, 0, 0))]
    shots.append(p)
    print(f"CHECK beam from Muzzle_{n:02d}:", "crosses the hull" if any(hits) else "clear")
for n in (1, 2):
    p = ship[f"Launcher_{n:02d}"].matrix_world.translation
    ways = [Vector((math.cos(rad(60 * k)), 0, math.sin(rad(60 * k)))) for k in range(6)]
    hits = [hull_tree.ray_cast(p + d * .49 + Vector((0, -.05, 0)), Vector((0, -1, 0)), 400)[0] for d in ways]
    bore = min(hull_tree.ray_cast(p + Vector((0, 3.0, 0)), d, 5)[3] or 9 for d in ways)
    print(f"CHECK torpedo from Launcher_{n:02d}:", "crosses the hull" if any(hits) else "clear", f"bore radius {bore:.2f} m, torpedo 0.49 m")

# ---------------------------------------------------------------- 21: defending herself
st = Stage()
st.space_light()


def ghost(name, m):
    for src in tops[name].children_recursive:
        if src.type == "MESH":
            o = src.copy()
            o.parent = None
            st.col.objects.link(o)
            o.matrix_world = m


for p in shots:
    ghost("beam", Matrix.LocRotScale(p, AIM.to_track_quat("-Y", "Z"), Vector((1, 260, 1))))
p = ship["Launcher_01"].matrix_world.translation
ghost("torpedo", T(p + Vector((0, -24, 0))))
ghost("beam", Matrix.LocRotScale(p + Vector((0, -22.2, 0)), Vector((0, 1, 0)).to_track_quat("-Y", "Z"), Vector((.6, 7, .6))))
ghost("shield", Matrix())
for top in tops.values():
    for o in top.children_recursive:
        o.hide_render = True
for y in range(-32, 10, 7):
    st.lamp("POINT", 380, (1, .82, .56), (0, y, 12.5))
st.shoot("21_combat", (112, -160, 70), (4, -10, 0), 50)
if "close" in OPT:
    st.shoot("c6_shield", (-150, -40, 60), (0, -4, 0), 45)
