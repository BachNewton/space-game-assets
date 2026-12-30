"""Builds the Borrowed Fortune's effect models and the combat picture.

Run after build_ship.py:  blender --background --factory-startup --python-exit-code 1 --python build_effects.py

Writes effects/beam.glb, torpedo.glb, tractor_beam.glb, shield.glb and renders/21_combat.png. The shield is wrapped
round the finished ship, read from borrowed_fortune.glb with its guns raised, so it always fits the hull.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from loose_tide_kit import *                     # noqa: E402,F403
from mathutils.bvhtree import BVHTree            # noqa: E402

scene = start(60)
os.makedirs(os.path.join(HERE, "effects"), exist_ok=True)
N1 = 512


def clear(name, color, alpha, glow):
    m = material(name, color, 0, .6, glow)
    m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = alpha
    m.surface_render_method = "BLENDED"
    return m


def save(name, rt):
    unwrap(rt)
    export("effects/" + name, rt)
    tally(name, rt)


FWD = basis((0, 0, 0), (1, 0, 0), (0, 0, 1), (0, -1, 0))             # local Z along the firing line

# ---------------------------------------------------------------- beam: a hot core in a ragged sleeve
beam = new_root("Beam")
bm = bmesh.new()
lathe(bm, FWD, [(0, .055), (1, .055)], [0], 12)
finish(bm, "Beam_Core", beam, mats=[material("Beam core", (.55, .95, 1), 0, .5, 4)])
ang = [2 * math.pi * k / 16 for k in range(17)]
rag = np.clip(np.abs(noise(N1, 14, 3, .25)) * 1.4, 0, 1)
sheet("Beam_Sleeve", beam, [[V((math.cos(a) * .15, -y, math.sin(a) * .15)) for a in ang] for y in (0, .5, 1)],
      energy("Beam sleeve", .10 + .45 * rag, 1.6))
save("beam", beam)

# ---------------------------------------------------------------- torpedo: a gas bottle with a salvaged motor
torp = new_root("Torpedo")
bm = bmesh.new()
A = aft_frame(0, -1.4, 0)
lathe(bm, A, [(0, .05), (.06, .16), (.22, .25), (.40, .29), (.62, .30)], [CORAL, CORAL, CORAL, METAL], 24)
lathe(bm, A, [(.62, .30), (1.75, .30)], [TURQ], 24)
lathe(bm, A, [(1.75, .30), (1.85, .26), (2.35, .26), (2.45, .22)], [METAL, PALE, METAL], 24)
lathe(bm, A, [(2.45, .14), (2.55, .13), (2.80, .24), (2.80, .20), (2.60, .11)], [DARK, METAL, METAL, DARK], 20)
lathe(bm, A, [(2.61, .10), (2.63, .09)], [CYAN], 16)
for z in (.75, 1.2, 1.62):
    lathe(bm, A, [(z - .035, .32), (z + .035, .32)], [MUST if z == 1.2 else DARK], 24)
for k in range(4):                                                   # stub fins carry the steering jets
    G = A @ Matrix.Rotation(math.pi / 4 + k * math.pi / 2, 4, "Z")
    quadset(bm, [G @ V((x, y, z)) for y in (-.018, .018) for x, z in ((.24, 1.95), (.40, 2.15), (.40, 2.42), (.24, 2.42))],
            ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)), METAL if k % 2 else CORAL)
cbox(bm, A @ T(0, -.33, 1.42), (.16, .08, .30), DARK, .02)           # bolted-on guidance box and its wire
tube(bm, [A @ V((0, -.33, 1.28)), A @ V((.10, -.34, 1.0)), A @ V((.05, -.31, .5))], .016, MUST, 6, .1)
for k in range(6):
    a = 2 * math.pi * k / 6
    box(bm, A @ Matrix.Rotation(a, 4, "Z") @ T(.285, 0, .47), (.03, .09, .09), CYAN)
finish(bm, "Torpedo_Body", torp)
marker("Exhaust", torp, (0, 1.4, 0), (0, 1, 0), size=.3)
save("torpedo", torp)

# ---------------------------------------------------------------- tractor beam: wide, soft, ringed, slowly pulling in
trac = new_root("TractorBeam")
ang = [2 * math.pi * k / 32 for k in range(33)]
u = np.linspace(0, 1, N1)
streak = np.clip(1 - np.abs(noise(N1, 10, 8, .2)) * 5, 0, 1)
sheet("Tractor_Cone", trac, [[V((math.cos(a) * r, -y, math.sin(a) * r)) for a in ang] for y, r in ((0, .05), (.25, .11), (.6, .20), (1, .30))],
      energy("Tractor cone", (.05 + .16 * streak) * (1 - .55 * u)[None, :], 1.0))
band = energy("Tractor bands", np.repeat(.55 * np.exp(-(np.linspace(-1, 1, 64) / .45) ** 2)[None, :], 64, 0), 1.2)
for k, y in enumerate((.14, .32, .52, .74, .97)):
    r = .05 + .25 * y ** .85
    sheet(f"Tractor_Band_{k + 1}", trac, [[V((math.cos(a) * r, -y - d, math.sin(a) * r)) for a in ang] for d in (-.025, .025)], band)
save("tractor_beam", trac)

# ---------------------------------------------------------------- the ship, guns raised
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "borrowed_fortune.glb"))
ship = [o for o in bpy.data.objects if o not in before]
hull = [o for o in ship if o.type == "MESH" and not is_data(o)]
for o in ship:
    o.hide_render = o not in hull


def solid():
    """Every visible hull part in the current pose as one search tree."""
    bpy.context.view_layer.update()
    verts, faces = [], []
    for o in hull:
        if not o.name.startswith("BayField"):
            n = len(verts)
            verts += [o.matrix_world @ v.co for v in o.data.vertices]
            faces += [[n + i for i in p.vertices] for p in o.data.polygons]
    return verts, BVHTree.FromPolygons(verts, faces)


play("Weapons_Deploy")
scene.frame_set(45)
verts, tree = solid()
arr = np.array(verts)

# ---------------------------------------------------------------- shield: a crackling skin about 4 m off the hull
GAP, ALONG, AROUND = 4.45, 36, 32
Y0, Y1 = arr[:, 1].min() - GAP + .05, arr[:, 1].max() + GAP - .05
ys = [Y0 + (Y1 - Y0) * (.6 * (1 - math.cos(math.pi * i / ALONG)) / 2 + .4 * i / ALONG) for i in range(ALONG + 1)]
mid = []
for y in ys:                                                         # a centreline that stays inside the lopsided hull
    near = arr[np.abs(arr[:, 1] - min(max(y, arr[:, 1].min()), arr[:, 1].max())) < 1.5]
    mid.append([(near[:, k].min() + near[:, k].max()) / 2 for k in (0, 2)])
mid = np.array(mid)
for _ in range(3):
    mid[1:-1] = (mid[:-2] + 2 * mid[1:-1] + mid[2:]) / 4


def around(i, k, r):
    a = 2 * math.pi * k / AROUND
    return V((mid[i][0] + math.cos(a) * r, ys[i], mid[i][1] + math.sin(a) * r))


R = np.zeros((ALONG + 1, AROUND))
for i in range(ALONG + 1):
    for k in range(AROUND):
        r = 45.0
        while r > .05:                                               # walk in until the hull is GAP away
            d = tree.find_nearest(around(i, k, r))[3] - GAP
            if d < .03:
                break
            r -= d
        R[i, k] = max(r, .05)
for _ in range(2):                                                   # relax the folds, never at the hull's expense
    R[1:-1] = np.maximum((R[:-2] + 2 * R[1:-1] + R[2:]) / 4, R[1:-1] * .985)
    R = np.maximum((np.roll(R, 1, 1) + 2 * R + np.roll(R, -1, 1)) / 4, R * .985)
rows = [[around(i, k % AROUND, R[i, k % AROUND]) for k in range(AROUND + 1)] for i in range(ALONG + 1)]

warp = noise(1024, 6, 11)
fine, slow, holes = noise(1024, 16, 21, .6), noise(1024, 5, 31, .6), noise(1024, 3, 47)
arcs = np.clip(1 - np.abs(fine + .35 * warp) * 9, 0, 1) ** 1.6       # thin crackling threads
veil = np.clip(1 - np.abs(slow + .4 * warp) * 2.2, 0, 1) ** 2        # broad soft currents
cover = np.clip(.5 + holes * 1.7, .06, 1)                            # patches where the skin wears thin
shield = new_root("Shield")
sheet("ShieldFlow", shield, rows, energy("Shield flow", .012 + (.26 * arcs * (.35 + .65 * veil) + .13 * veil) * cover, 1.5))
g = np.linspace(-1, 1, 64)
flick = .55 + .45 * np.interp(np.arange(256) / 256, np.arange(1024) / 1024, noise(1024, 12, 5)[0])
soft = energy("Shield edge", np.outer(.55 * np.exp(-(np.abs(g) / .28) ** 1.3) * np.clip((1 - np.abs(g)) * 4, 0, 1), flick), 1.6)
bm = bmesh.new()
uv = bm.loops.layers.uv.new("UVMap")
for side in (1, -1):                                                 # glow along the port and starboard outline
    strip = []
    for i in range(ALONG + 1):
        k = max(range(AROUND), key=lambda k: side * rows[i][k].x)
        c, a, b = rows[i][k], rows[i][(k + 1) % AROUND], rows[i][(k - 1) % AROUND]
        w = min(1.5, .8 * R[i, k])
        da, db = (a - c), (b - c)
        strip.append([bm.verts.new(p + V((side * .06, 0, 0))) for p in
                      (c + da.normalized() * w, c + da.normalized() * w * .4, c, c + db.normalized() * w * .4, c + db.normalized() * w)])
    for i in range(ALONG):
        for j in range(4):
            f = bm.faces.new((strip[i][j], strip[i][j + 1], strip[i + 1][j + 1], strip[i + 1][j]))
            f.smooth = True
            for loop, (p, q) in zip(f.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))):
                loop[uv].uv = (p / ALONG, (0, .3, .5, .7, 1)[q])
finish(bm, "ShieldEdge", shield, mats=[soft])["ready_uv"] = 1
save("shield", shield)
skin = BVHTree.FromPolygons([p for row in rows for p in row], [[i * (AROUND + 1) + k, i * (AROUND + 1) + k + 1, (i + 1) * (AROUND + 1) + k + 1, (i + 1) * (AROUND + 1) + k]
                                                               for i in range(ALONG) for k in range(AROUND)])
for names, f in ((("Weapons_Deploy",), 45), (("BayDoor_Open",), 90)):
    play(*names)
    scene.frame_set(f)
    vs, _ = solid()
    gaps = [skin.find_nearest(v)[3] for v in vs]
    print("CHECK shield clearance", names[0], "min %.2f m" % min(gaps))
play("Weapons_Deploy")
scene.frame_set(45)
out = [tree.find_nearest(p)[3] for row in rows for p in row]
print("CHECK shield height above hull: median %.1f, largest %.1f m" % (float(np.median(out)), max(out)))

# ---------------------------------------------------------------- firing lines
bpy.context.view_layer.update()
aims = {o.name: o for o in ship if o.type == "EMPTY" and o.name.startswith(("Muzzle_", "Launcher_", "Tractor_"))}
for n, o in sorted(aims.items()):
    d = (o.matrix_world.to_3x3() @ V((0, -1, 0))).normalized()
    hit = tree.ray_cast(o.matrix_world.translation + d * .3, d)
    print("CHECK line", n, [round(c, 2) for c in d], "clear" if hit[0] is None else "BLOCKED at %.1f m" % hit[3])

# ---------------------------------------------------------------- combat picture
cam = space(scene)
key, rim, fill = suns()
for o in ship:
    if o.name.startswith("Glow_") or o.name.startswith("FTL_Glow"):
        o.animation_data_clear()
        o.scale = (1, 1, 1) if o.name.startswith("Glow_") else o.scale


def fire(name, at, scale, along=0.0):
    M = aims[at].matrix_world
    for src in {"beam": beam, "torp": torp}[name].children_recursive:
        if src.type == "MESH":
            ob = link(bpy.data.objects.new("shot", src.data), None)
            loc, rot, _ = M.decompose()
            ob.matrix_world = Matrix.Translation(loc + rot @ V((0, -along, 0))) @ rot.to_matrix().to_4x4() @ Matrix.Diagonal((*scale, 1))


for rt in (beam, torp, trac):
    for o in rt.children_recursive:
        o.hide_render = True
fire("beam", "Muzzle_03", (2.6, 300, 2.6))
fire("torp", "Launcher_01", (1.5,) * 3, 15)
fire("torp", "Launcher_02", (1.5,) * 3, 11)
for k, d in ((key, (.62, .38, -.68)), (rim, (-.8, -.5, .1)), (fill, (.72, .80, -.30))):
    toward(k, d)
frame_on(cam, hull + [o for o in shield.children if o.name == "ShieldFlow"], (.74, .74, -.34), .98)
if wanted("21_combat"):
    render("21_combat")
