"""Builds Quiet Address, the Veiled Assembly's anchorage.

Run:  python ../tools/run_blender.py build_station.py [view names]     (after a full build_ship.py)

Writes quiet_address.blend/.glb and renders 15 to 18. Metres, +Z up.
From outside it is a low heap of folded dark facets. The blades are cloaks: under each one lies a slip for a starship, open at
one end only, and no two openings face the same way, so nobody outside can see who is docked. Traffic control, radiators,
cargo and the crew routes are all on the hidden inner side. Clamps, gangways and service arms are placed by measuring the real
unspoken_answer.glb. Everything about a berth is worked out in the docked ship's own axes, then moved by the berth's matrix.
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "build_ship.py"), encoding="utf8") as f:
    SHIP_SOURCE = f.read()
part = lambda a, b: SHIP_SOURCE.split(a)[1].split(b)[0]
exec(SHIP_SOURCE.split("# ======================== KIT END")[0])
exec("#" + part("- energy: textures and force fields", "# ---------------------------------------------------------------- hull geometry"))
exec(part("# -------- SHARED AIRLOCK", "# -------- END SHARED AIRLOCK"))
exec(part("# -------- SHARED HANGAR", "# -------- END SHARED HANGAR"))
from mathutils.bvhtree import BVHTree

ASKED = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
IDLE = 240
root = new_empty("QuietAddress", None, size=12)


# ================================================================ the real ship, measured and then removed
def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, path))
    got = [o for o in bpy.data.objects if o not in before]
    for o in got:
        if o.animation_data:
            o.animation_data.action = None
            for t in o.animation_data.nla_tracks:
                t.mute = True
    bpy.context.view_layer.update()
    return got


HIDDEN = ("Collision_", "Trigger_", "BayField", "Icosphere")
plain = lambda o: o.name.split(".")[0]
SHIP_OBS = load("unspoken_answer.glb")
sv, sf, sn = [], [], []
for o in SHIP_OBS:
    if o.type == "MESH" and not o.name.startswith(HIDDEN):
        b0 = len(sv)
        sv += [o.matrix_world @ v.co for v in o.data.vertices]
        for p in o.data.polygons:
            sf.append(tuple(i + b0 for i in p.vertices))
            sn.append(o.name)
SHIP_TREE = BVHTree.FromPolygons(sv, sf)
cv, cf = [], []
for o in SHIP_OBS:
    if o.type == "MESH" and o.name.startswith("Collision_"):
        b0 = len(cv)
        cv += [o.matrix_world @ v.co for v in o.data.vertices]
        cf += [tuple(i + b0 for i in p.vertices) for p in o.data.polygons]
SOLID_TREE = BVHTree.FromPolygons(cv, cf)
PORT = next(o for o in SHIP_OBS if plain(o) == "Port_01").matrix_world.translation.copy()
print("SHIP PORT", tuple(round(c, 2) for c in PORT), "size", [(round(min(p[i] for p in sv), 1), round(max(p[i] for p in sv), 1)) for i in range(3)])


def flat_spot(y, z, r=.85):
    """Where a pad coming from the core side would land, if the hull is flat enough there."""
    hits = [SHIP_TREE.ray_cast(Vector((27, y + a * r, z + b * r)), -X) for a in (-1, -.5, 0, .5, 1) for b in (-1, -.5, 0, .5, 1)]
    if any(h[0] is None or h[0].x < 9 for h in hits):
        return None
    P = np.array([h[0] for h in hits])
    c = P.mean(0)
    n = Vector(np.linalg.svd(P - c)[2][-1])
    n = n if n.x > 0 else -n
    off = (P - c) @ np.array(n)
    if off.max() - off.min() > .11 or n.x < .8:
        return None
    return Vector(c) + n * float(off.max()), n, sn[hits[12][2]]


SPOTS = []
for lo, hi in ((-36, -15), (29, 36), (37, 48)):      # clear of the hangar, the drive doors, the airlock and the port
    found = [(s, y, z) for y in np.arange(lo, hi, .5) for z in np.arange(-.5, 3.6, .5) if (s := flat_spot(float(y), float(z)))]
    if found:
        mid = (lo + hi) / 2
        best = min(found, key=lambda t: abs(t[1] - mid) + abs(t[2] - 1))
        SPOTS.append(best[0])
print("CLAMP SPOTS", [(tuple(round(c, 2) for c in p), tuple(round(c, 2) for c in n), who) for p, n, who in SPOTS])
assert len(SPOTS) >= 2
SERVICE = []
for y in (-20.0, 38.0):                              # umbilical arms meet the lower flank
    reach = [SOLID_TREE.ray_cast(Vector((27, y + dy, -4.6 + dz)), -X)[0] for dy in np.arange(-.8, .81, .2) for dz in np.arange(-.8, .81, .2)]
    SERVICE.append((y, max(q.x for q in reach if q) + .3))       # stops short of the collision shape: players dock by hand
print("SERVICE hull at", [(y, round(x, 2)) for y, x in SERVICE])

# ================================================================ layout
BERTHS = [("Berth_01", T(-58, 0, 8) @ R(-7, "Z")), ("Berth_02", T(58, 4, -8) @ R(169, "Z"))]
WALL = 27.0                                          # the core wall stands 27 m from the docked ship's keel line, 12 m off its flank
(M1, M2) = (m for _, m in BERTHS)
CORE = {
    "Stbd": (-M1.col[0].xyz, M1 @ Vector((WALL, 0, 0))), "Port": (-M2.col[0].xyz, M2 @ Vector((WALL, 0, 0))),
    "Top": ((.2, 0, 1), (0, 0, 34)), "ForeTop": ((.1, -.55, 1), (0, -30, 34)), "AftTop": ((-.1, .42, 1), (0, 34, 34)),
    "Fore": ((.30, -1, -.10), (0, -58, 0)), "Aft": ((-.28, 1, -.08), (0, 58, 0)),
    "BellyStbd": ((-.55, 0, -1), (-31, 0, -20)), "BellyPort": ((.5, 0, -1), (31, 0, -26)), "Keel": ((0, 0, -1), (0, 0, -36)),
}
core = Shell(CORE, 1.8, 3.0, 1.35, (12, 7))
up17 = lambda p: Vector((-3, -4, 28)) + (Vector(p) - Vector((4, -10, 4))) * 1.75
TOWER = {
    "Brow": ((.12, -.78, 1), up17((4, -21.5, 7.6))), "Roof": ((-.09, -.12, 1), up17((4, -4, 14.4))), "Rear": ((0, 1, .35), up17((2, -1.5, 12))),
    "Stbd": ((-1, -.30, .5), up17((-2.5, -6, 11))), "Port": ((1, -.10, .40), up17((10, -8, 11))), "Base": ((0, 0, -1), up17((0, 0, 4))),
}
tower = Shell(TOWER, 1.6, 2.6, 1.15, (9, 5.4), skip=("Base",))
print("TOWER BASE BURIED", [core.inside(p) for t, p in tower.verts if "Base" in t])
BAY = (14.5, 7.45, 15.4)
bay_open = [core.carve("Fore", (-12, -58, 2), BAY[0], BAY[1]), core.carve("Aft", (13, 58, 0), BAY[0], BAY[1])]
crew_airlock(root, 0, core, "Fore", (6, -58, 0))
crew_airlock(root, 1, core, "Aft", (-8, 58, 0))
walls = {"Berth_01": "Stbd", "Berth_02": "Port"}
pockets, control = {}, {}
for name, M in BERTHS:
    pockets[name] = core.carve(walls[name], M @ Vector((WALL, PORT.y, PORT.z)), 4.6, 4.6)
    control[name] = core.carve(walls[name], M @ Vector((WALL, 41, 7)), 13, 3.4)


def along(facet, p, room=2.6):
    """The farthest spot on the same facet, level with p, where an opening still has room on every side."""
    f = core.facets[facet]
    c = f.inv @ Vector(p)
    n = len(f.pts)
    turn = 1 if area(f.pts) > 0 else -1

    def fits(x):
        return all(turn * ((f.pts[(i + 1) % n][0] - f.pts[i][0]) * (y - f.pts[i][1]) - (f.pts[(i + 1) % n][1] - f.pts[i][1]) * (q - f.pts[i][0])) > 0
                   for i in range(n) for q in (x - room, x + room) for y in (c.y - room, c.y + room))
    spots = [x for x in np.arange(-70, 70, .5) if fits(x) and abs(x - c.x) > 8]
    x = max(spots, key=lambda v: abs(v - c.x))
    return f.fr @ Vector((x, c.y, 0))


for i, (f, p) in enumerate((("ForeTop", (-20, -46, 28)), ("ForeTop", along("ForeTop", (-20, -46, 28))), ("AftTop", (-10, 48, 28)), ("AftTop", along("AftTop", (-10, 48, 28))),
                            ("BellyStbd", (-22, -34, -26)), ("BellyPort", (20, 30, -30)))):
    thruster_port(core, f, p, root, f"Keeper{i + 1}", i * 4 + 1, 1.3)
in_core, in_tower = (lambda p: core.inside(p, -.3)), (lambda p: tower.inside(p, -.3))
core.build(root, "Core", {"Top": PLUM, "Fore": PLUM, "Aft": PLUM, "Port": BLACK}, True, in_tower)
tower.build(root, "Tower", {"Brow": PLUM, "Port": PLUM}, True, in_core)
core.joints(root, "JointFrames_Core", in_tower)
tower.joints(root, "JointFrames_Tower", in_core)
stamp("core")

# ================================================================ the cloaks, in the docked ship's axes: underside corners (x, y, z)
roof_z = lambda x: 29.5 + (x - 4) * .12
FOLD1, FOLD2, FOOT = (-10, roof_z(-10)), (-38, 4.0), (-31, -19.0)
CLOAK = {
    "Berth_01": {"Roof": ((30, -60), (30, 61), (-10, 52), (-10, -64)), "Shoulder": ((-64,), (52,), (40,), (-52,)), "Skirt": ((-52,), (40,), (18,), (-36,))},
    "Berth_02": {"Roof": ((30, -57), (30, 52), (-10, 60), (-10, -66)), "Shoulder": ((-66,), (60,), (46,), (-48,)), "Skirt": ((-48,), (46,), (30,), (-20,))},
}
BLADES = {}
KB = 1.15


def blade(name, corners, M, thick=4.2, tone=BLACK):
    """A folded facet: a thin armoured slab with chamfered edges, its underside through the given corners."""
    q = [M @ Vector(p) for p in corners]
    n = (q[1] - q[0]).cross(q[2] - q[0]).normalized()
    if n.dot(M @ Vector((-4, 0, 0)) - q[0]) > 0:
        n.negate()
    mid = sum(q, Vector()) / 4
    planes = {"Out": (n, q[0] + n * thick), "In": (-n, q[0])}
    for i in range(4):
        a, b = q[i], q[(i + 1) % 4]
        e = (b - a).cross(n).normalized()
        if e.dot(mid - a) > 0:
            e.negate()
        planes[f"Edge{i + 1}"] = (e + n * .45, a)
    s = Shell(planes, 1.2, 1.4, KB, (13, 8))
    s.build(root, name, {"Out": tone, "In": SHADOW, **{f"Edge{i}": PLUM for i in range(1, 5)}})
    s.joints(root, f"JointFrames_{name}", lit=lambda a, b: "In" in (a, b))
    BLADES[name] = s
    collision(name, root, [p for _, p in s.verts])
    return s


for name, M in BERTHS:
    c = CLOAK[name]
    blade(f"{name}_Roof", [(x, y, roof_z(x)) for x, y in c["Roof"]], M, 4.2, PLUM)
    sh, sk = [y for (y,) in c["Shoulder"]], [y for (y,) in c["Skirt"]]
    blade(f"{name}_Shoulder", [(FOLD1[0] - 1.6, sh[0], FOLD1[1] - 1.3), (FOLD1[0] - 1.6, sh[1], FOLD1[1] - 1.3), (FOLD2[0], sh[2], FOLD2[1]), (FOLD2[0], sh[3], FOLD2[1])], M, 4.2, BLACK)
    blade(f"{name}_Skirt", [(FOLD2[0] + .3, sk[0], FOLD2[1] - 2), (FOLD2[0] + .3, sk[1], FOLD2[1] - 2), (FOOT[0], sk[2], FOOT[1]), (FOOT[0], sk[3], FOOT[1])], M, 3.4, PLUM)
    blade(f"{name}_Nose", [(24, -66, 27), (-7, -70, 24), (-2, -65, -9), (17, -63, -6)], M, 3.6, BLACK)
stamp("cloaks")

# ---- frames under the cloaks: each runs from deep in the core wall, along the roof and down the outer side
for name, M in BERTHS:
    bm = bmesh.new()
    P = lambda x, y, z: M @ Vector((x, y, z))
    lines = []
    for y in (-44, -28, -12, 4, 20, 36):
        path = [(33, roof_z(33) - 1.2), (FOLD1[0] - .6, FOLD1[1] - 1.6), (FOLD2[0] + 1.9, FOLD2[1] - .2)]
        sk = [v for (v,) in CLOAK[name]["Skirt"]]
        if sk[3] + 3 < y < sk[2] + 3:
            path.append((FOOT[0] + 1.6, FOOT[1] + 1.5))
        for (x0, z0), (x1, z1) in zip(path, path[1:]):
            d = Vector((x1 - x0, 0, z1 - z0))
            up = Vector((-d.z, 0, d.x)).normalized()
            fr = M @ basis(d, up, ((x0 + x1) / 2, y, (z0 + z1) / 2))
            s = 1 if (fr.col[2].xyz).dot(M @ Vector((-6, y, 4)) - fr.translation) > 0 else -1
            ln = d.length + 1.4
            box(bm, fr, (ln, 1.0, 2.2), BLACK)
            for e in (-1, 1):
                box(bm, fr @ T(0, 0, e * 1.1), (ln, 1.9, .24), SILVER)
            box(bm, fr @ T(0, 0, s * 1.26), (ln - 3, .22, .12), LIGHT, False)
            for j in range(int(ln / 7)):             # stiffening webs and work lamps
                xx = (j + .5) * 7 - int(ln / 7) * 3.5
                box(bm, fr @ T(xx, 0, 0), (.2, 1.7, 2.1), PLUM)
                if j % 2:
                    box(bm, fr @ T(xx + 1.2, .75, s * 1.27), (1.4, .3, .16), CABIN, False)
        a, b = P(29, y, 15), P(13, y, roof_z(13) - 1.6)               # knee brace back to the wall
        rod(bm, a, b, .55, SILVER, 8)
        for q in (a, b):
            turned(bm, basis(X, (b - a), q), ((-1.0, .8), (-.6, 1.05), (.6, 1.05), (1.0, .8)), BLACK, 8)
    for x, z, y0, y1 in ((FOLD1[0] - .4, FOLD1[1] - 3.0, -46, 38), (FOLD2[0] + 3.0, FOLD2[1] + .2, -46, 38), (20, roof_z(20) - 2.8, -46, 38)):
        rod(bm, P(x, y0, z), P(x, y1, z), .42, SILVER, 8)             # fore-and-aft ties, with service pipes beside them
        rod(bm, P(x + .8, y0, z + .5), P(x + .8, y1, z + .5), .2, PLUM, 6)
    finish(bm, f"{name}_Frames", root)

# ---- radiators under the shoulders: finned and glowing between the fins, pointed at empty space below
bm = bmesh.new()
box(bm, Matrix(), (12, 11, .3), SHADOW)
for s in (-1, 1):
    box(bm, T(0, s * 5.6, .1), (12.4, .5, .7), SILVER)
    box(bm, T(s * 6.1, 0, .1), (.5, 11.6, .7), SILVER)
for i in range(15):
    x = (i - 7) * .78
    box(bm, T(x, 0, .55) @ R(24, "Y"), (.12, 10.6, .95), PLUM, False)
    if i < 14:
        box(bm, T(x + .39, 0, .17), (.18, 10.4, .06), LIGHT, False)
for y in (-2.7, 2.7):
    rod(bm, (-5.8, y, .85), (5.8, y, .85), .14, SILVER, 6)
fins = finish(bm, "Radiator", None)
fin_mesh = fins.data
bpy.data.objects.remove(fins)
k_ = 0
for name, M in BERTHS:
    d = Vector((FOLD2[0] - FOLD1[0], 0, FOLD2[1] - FOLD1[1])).normalized()
    inn = Vector((-d.z, 0, d.x))
    inn = inn if inn.dot(Vector((10, 0, -10))) > 0 else -inn
    c = Vector(((FOLD1[0] + FOLD2[0]) / 2, 0, (FOLD1[1] + FOLD2[1]) / 2)) + inn * .5
    for y in (-36, -20, -4, 12, 28):
        k_ += 1
        place(fin_mesh, f"Radiator_{k_:02d}", root, M @ basis(Y, inn, c + Y * y))

# ================================================================ mechanisms and dressing of each berth
crew_n = 0
for bi, (name, M) in enumerate(BERTHS):
    P = lambda x, y, z: M @ Vector((x, y, z))
    out = -M.col[0].xyz                              # from the core wall towards the ship
    # ---- gangway: a lit tube in two sliding stages that meets the ship's collar
    pk = pockets[name]
    ax = basis(M.col[1].xyz, out, P(WALL, PORT.y, PORT.z))            # local z runs to the ship
    bm = bmesh.new()
    bay_box(bm, pk, 4.6, 4.6, 8.6, k=.8, lip=.15, sill=.5, lamps=True)
    turned(bm, ax @ T(0, 0, -.35), ((0, 2.25), (.7, 2.25), (.7, 1.84), (0, 1.84)), SILVER, 24, False)
    finish(bm, f"{name}_GangwayPocket", root)
    travel = WALL - PORT.x                           # from the wall face to the face of the ship's collar
    stow = 1.4                                       # how far the stowed tube stands out of the wall
    for st, (r, ln) in enumerate(((1.78, 7.6), (1.50, 7.6))):
        full = travel if st else (travel + stow) / 2 + .3
        z_out = stow if st else stow - .35
        g = new_empty(f"{name}_GangwayStage{st + 1}", root, ax @ T(0, 0, z_out), .6)
        bm = bmesh.new()
        end = -.62 if st else 0
        turned(bm, Matrix(), ((-ln, r - .10), (-ln, r), (end, r), (end, r - .10), (-ln, r - .10)), PLUM, 24, False)
        for j in range(7):
            z = -ln + .5 + j * (ln - 1.3) / 6
            turned(bm, T(0, 0, z), ((-.08, r), (-.08, r + .055), (.08, r + .055), (.08, r)), SILVER, 24, False)
        box(bm, T(-1.02 if not st else -.94, 0, -ln / 2 - .2), (.10, 1.9, ln - .8), BLACK)
        for s in (-1, 1):
            box(bm, T(.75, s * .85, -ln / 2 - .2), (.06, .12, ln - 1), CABIN)
            rod(bm, (-.05, s * (r - .28), -ln + .3), (-.05, s * (r - .28), -.7), .03, SILVER, 6)
        if st:                                       # mating head: the shared 2.4 m collar with 12 bolts
            turned(bm, Matrix(), ((-.75, 1.40), (-.75, 1.62), (-.45, 1.62), (-.22, 1.2), (0, 1.2), (0, .80), (-.6, .80), (-.75, 1.40)), SILVER, 28, False)
            for j in range(12):
                turned(bm, R(j * 30 + 15, "Z") @ T(.99, 0, -.02), ((0, .055), (.05, .055)), SHADOW, 6)
            for j in range(3):
                box(bm, R(j * 120, "Z") @ T(1.42, 0, -.16) @ R(38, "Y"), (.10, .5, .1), LIGHT)
        finish(bm, f"{name}_GangwayTube{st + 1}", g)
        collision(f"{name}_Gangway{st + 1}", g, [Vector((r * math.cos(a), r * math.sin(a), z)) for a in (math.tau * i / 10 for i in range(10)) for z in (-ln, 0)])
        p0 = g.matrix_basis.translation.copy()
        go = (full - z_out) if st else (travel - stow) / 2
        keys(f"{name}_Gangway_Extend", g, "location", [(1, tuple(p0)), (6, tuple(p0)), (100, tuple(p0 + out * go))])
        if st:
            exhaust_empty(f"Gangway_{bi + 1:02d}", g, (0, 0, 0), Z, 1)

    # ---- clamps: booms that slide out of the wall; each pad is cut to the angle of the hull where it lands
    for ci, (hit, n, _) in enumerate(SPOTS):
        c = new_empty(f"{name}_Clamp{ci + 1}", root, M @ T(25.4, hit.y, hit.z), 1)
        turn = basis(Y, -n, (0, 0, 0))               # pad axes, z into the hull
        bm = bmesh.new()
        box(bm, T(7.2, 0, 0), (13.2, .9, 1.1), PLUM)
        for s in (-1, 1):
            box(bm, T(7.2, s * .42, .52), (13.2, .14, .16), SILVER)
            box(bm, T(7.2, s * .42, -.52), (13.2, .14, .16), SILVER)
        for j in range(8):
            box(bm, T(1.6 + j * 1.6, 0, 0), (.16, 1.05, 1.24), SILVER)
        rod(bm, (.2, 0, 0), (1.2, 0, 0), .5, SILVER, 12)
        for j in range(4):                           # four small rams level the pad
            a = math.pi / 4 + j * math.pi / 2
            rod(bm, Vector((1.1, .45 * math.cos(a), .45 * math.sin(a))), turn @ Vector((.62 * math.cos(a), .62 * math.sin(a), -.36)), .09, SILVER, 6)
        box(bm, turn @ T(0, 0, -.24), (1.8, 1.8, .24), PLUM)
        box(bm, turn @ T(0, 0, -.07), (1.6, 1.6, .14), SHADOW)
        for s in (-1, 1):
            box(bm, turn @ T(s * .96, 0, -.24), (.10, 1.3, .14), LIGHT)
        finish(bm, f"{name}_ClampBoom{ci + 1}", c)
        collision(f"{name}_Clamp{ci + 1}", c, box_points(T(7.0, 0, 0), (13.6, 1.0, 1.2)) + box_points(turn @ T(0, 0, -.18), (1.8, 1.8, .34)))
        p0 = c.matrix_basis.translation.copy()
        goal = P(*hit) + M.to_3x3() @ n * .02
        t0 = 1 + ci * 6
        keys(f"{name}_Clamps", c, "location", [(1, tuple(p0)), (t0 + 1, tuple(p0)), (t0 + 70, tuple(goal))])
    bm = bmesh.new()                                 # wall guides for the booms
    for hit, n, _ in SPOTS:
        for s in (-1, 1):
            box(bm, M @ T(WALL - .5, hit.y + s * .85, hit.z), (1.6, .5, 2.2), SILVER)
            box(bm, M @ T(WALL - .5, hit.y, hit.z + s * .95), (1.6, 2.2, .5), SILVER)
        box(bm, M @ T(WALL - 1.33, hit.y, hit.z + 1.45), (.1, 1.6, .16), LIGHT)

    # ---- service arms: fuel, water, power and data booms folded along the wall
    for si, (y, hx) in enumerate(SERVICE):
        ln = 25.4 - hx
        turn_dir = 1 if si == 0 else -1              # folded towards the middle of the slip
        base = new_empty(f"{name}_ServiceArm{si + 1}_Pivot", root, M @ T(25.4, y, -4.6), .8)
        for s in (-1, 1):
            box(bm, M @ T(26.2, y, -4.6 + s * .75), (2.0, 1.2, .3), SILVER)
        a2 = bmesh.new()                             # modelled reaching out along -X, swung back to rest
        turned(a2, Matrix(), ((-.6, .55), (.6, .55)), SILVER, 14)
        for s in (-1, 1):
            rod(a2, (0, 0, s * .34), (-ln + 1.2, 0, s * .22), .10, SILVER, 8)
        for j in range(5):
            x0 = -.8 - j * (ln - 2.2) / 5
            rod(a2, (x0, 0, -.32), (x0 - (ln - 2.2) / 5, 0, .30), .06, SILVER, 6)
        for j, m in enumerate((BLACK, PLUM, BLACK)):
            pipe(a2, [(-.2, -.3 + j * .3, .52), (-ln * .5, -.24 + j * .24, .50), (-ln + 1.1, -.2 + j * .2, .36), (-ln + .5, -.2 + j * .2, 0)], .085, m, 8)
        box(a2, T(-ln + .7, 0, 0), (.7, .9, .9), PLUM)
        for j in (-1, 0, 1):
            turned(a2, T(-ln + .36, j * .24, 0) @ R(-90, "Y"), ((0, .10), (.22, .10), (.24, .13), (.34, .13), (.34, .07), (.1, .07)), SILVER, 10, False)
        box(a2, T(-ln + .7, 0, .5), (.5, .5, .1), LIGHT)
        arm = finish(a2, f"{name}_ServiceArm{si + 1}", base)
        collision(f"{name}_ServiceArm{si + 1}", arm, [(x, yy, z) for x in (-ln, .4) for yy in (-.45, .45) for z in (-.6, .6)])
        rest_a = -turn_dir * 90
        keys(f"{name}_ServiceArms", arm, "rotation_euler", [(1, (0, 0, math.radians(rest_a))), (6 + si * 8, (0, 0, math.radians(rest_a))), (80 + si * 8, (0, 0, 0))])
        arm.rotation_euler = (0, 0, math.radians(rest_a))
    # ---- wall furniture: catwalk to the gangway, doors, pipes, light bars that count down the last metres
    zc = PORT.z - 2.3
    box(bm, M @ T(WALL - .55, 8, zc - .75), (1.1, 60, .16), SILVER)
    for y in range(-22, 39, 4):
        rod(bm, P(WALL - 1.05, y, zc - .7), P(WALL - 1.05, y, zc + .4), .04, SILVER, 6)
        box(bm, M @ T(WALL - .5, y, zc - 1.05), (1.0, .14, .5), PLUM)
    for h in (-.15, .4):
        rod(bm, P(WALL - 1.05, -22, zc + h), P(WALL - 1.05, 38, zc + h), .04, SILVER, 6)
    for y in (-30, 13, 32):
        f = core.frame(walls[name], P(WALL, y, zc + .4))
        box(bm, M @ T(WALL - .05, y, zc + .4), (.16, 1.5, 2.3), SILVER)
        box(bm, M @ T(WALL - .12, y, zc + .35), (.16, 1.15, 2.05), BLACK)
        box(bm, M @ T(WALL - .16, y, zc + 1.7), (.16, 1.0, .12), LIGHT)
    for z, r, m in ((17, .5, PLUM), (18.3, .32, SILVER), (-12.5, .5, PLUM)):
        rod(bm, P(WALL - .7, -48, z), P(WALL - .7, 48, z), r, m, 10)
        for y in range(-44, 49, 11):
            box(bm, M @ T(WALL - .5, y, z), (1.2, .4, r * 2.6), BLACK)
    for i in range(12):
        box(bm, M @ T(WALL - .08, 52 - i * 8.6, 12.4), (.16, 2.2 + (i % 3 == 0) * 2.4, .35), CABIN if i % 3 == 0 else LIGHT, False)
    # docking target on the nose cloak, straight ahead of the pilot, and lights at the mouth
    tgt = M @ basis(X, Y, (6.5, -62.2, 6.0))
    for w in (6.5, 4.4, 2.3):
        for s in (-1, 1):
            box(bm, tgt @ T(0, s * w * .62, 0), (w * 2, .28, .3), LIGHT)
            box(bm, tgt @ T(s * w, 0, 0), (.28, w * 1.24, .3), LIGHT)
    box(bm, tgt @ T(0, 0, -1.5), (15, 10, .5), BLACK)
    for x in (-4, 0, 4):
        box(bm, tgt @ T(x, 2.5, -2.6), (.8, .8, 2.4), SILVER)
    y1 = CLOAK[name]["Roof"][1][1]
    for (x, y, z), m in (((29, min(y1, 56) - 1, roof_z(29) - .4), RED), ((-9, 50, roof_z(-9) - .5), GREEN), ((FOLD2[0] + 1.6, 36, FOLD2[1] + .4), GREEN), ((WALL - .1, 52, -9), RED)):
        turned(bm, M @ T(x, y, z) @ R(180, "X"), ((0, .8), (.35, .8), (.35, .55)), SILVER, 12, False)
        turned(bm, M @ T(x, y, z) @ R(180, "X"), ((.15, .5), (.5, .42), (.62, .15)), m, 12)
    finish(bm, f"{name}_WallEquipment", root)

    # ---- traffic control: a lit gallery sunk in the wall, looking along the approach
    bm = bmesh.new()
    cf = control[name]
    bay_box(bm, cf, 13, 3.4, 5.2, k=.7, lip=.12, sill=.5, lamps=True, frames=False)
    lx_y = 1 if cf.col[1].z > 0 else -1              # local y may point down
    d_ = lambda x, y, z: cf @ T(x, y * lx_y, -z)
    for x in (-6.4, -3.9, -1.3, 1.3, 3.9, 6.4):
        box(bm, d_(x, 0, 1.0), (.2, 3.4, .35), SILVER)
    box(bm, d_(0, -1.62, 3.0), (12.8, .14, 4.2), PLUM)
    for x in (-5.1, -2.6, 0, 2.6, 5.1):
        box(bm, d_(x, -.80, 1.7) @ R(-20 * lx_y, "X"), (2.0, .08, .8), BLACK)
        for i in (-1, 0, 1):
            box(bm, d_(x + i * .6, -.70, 1.72) @ R(-20 * lx_y, "X"), (.5, .06, .45), LIGHT)
        box(bm, d_(x, -1.1, 2.9), (.5, .1, .5), PLUM)
        box(bm, d_(x, -.70, 3.15), (.5, .8, .1), PLUM)
        box(bm, d_(x, .5, 5.1), (1.9, 1.2, .1), GLASS)
        for i in range(5):
            box(bm, d_(x - .7 + i * .35, .35 + .06 * i, 5.0), (.2, .2 + .1 * ((i * 3) % 4), .06), LIGHT)
    finish(bm, f"{name}_TrafficControl", root)
    pane = bmesh.new()
    if "Station glass" not in bpy.data.materials:
        MATS.append(material("Station glass", (.50, .42, .55), 0, .05, 0, .10))
        PANE = len(MATS) - 1
    box(pane, cf @ T(0, 0, -.95), (12.8, 3.3, .06), PANE)
    finish(pane, f"{name}_TrafficGlass", root)

    # ---- docking data
    nn = f"{bi + 1:02d}"
    new_empty(f"Dock_{nn}_Rest", root, M, 6, "ARROWS")
    new_empty(f"Dock_{nn}_Approach", root, M @ T(0, 135, 0), 6, "ARROWS")
    new_empty(f"Dock_{nn}_Hold", root, M @ T(-20, 240, 30), 6, "ARROWS")
    trigger(f"Trigger_{nn}", root, M @ T(-3.5, 0, 3), (48, 112, 34))
    for j in range(9):                               # running guide lights along the roof
        ob = new_empty(f"{name}_Guide{j + 1}", root, M @ T(8, 46 - j * 11, roof_z(8) - 3.4), .5)
        g = bmesh.new()
        box(g, Matrix(), (.5, 5.0, .3), DRIVE)
        lt = finish(g, f"{name}_GuideLight{j + 1}", ob)
        t = 1 + j * 14
        for start in (0, 120):
            pass
        small = (.25, .12, .25)
        keys("Station_Idle", lt, "scale", [(1, small if j else (1, 1, 1)), *([(t, small), (t + 7, (1, 1, 1))] if j else []), (t + 40, small), (IDLE + 1, small if j else (1, 1, 1))] if j else
             [(1, (1, 1, 1)), (40, small), (IDLE - 8, small), (IDLE + 1, (1, 1, 1))], "LINEAR")
        lt.scale = small if j else (1, 1, 1)
stamp("berths")

# ================================================================ small-craft bays
PAD = (Vector((-.45, -2.527, -3.063)), Vector((-1.5, 2.073, -3.063)), Vector((1.35, 2.073, -3.063)))     # the Sealed Note's gear
decks = []
for i, fr in enumerate(bay_open):
    nn = f"{i + 3:02d}"
    tag = f"CraftBay_{i + 1:02d}"
    deck, into, dxs, _ = furnish_hangar(root, tag, i + 1, f"{tag}_Door", f"{tag}_Door_Open", fr, *BAY)
    decks.append(deck)
    rest = basis((-into).cross(Z), Z, (deck @ Vector((0, CRAFT_Y, .045))) - Z * PAD[0].z)
    new_empty(f"Dock_{nn}_Rest", root, rest, 2, "ARROWS")
    new_empty(f"Dock_{nn}_Lift", root, T(0, 0, LIFT) @ rest, 2, "ARROWS")
    new_empty(f"Dock_{nn}_Approach", root, T(*(-into * 34 + Z * LIFT)) @ rest, 2, "ARROWS")
    new_empty(f"Dock_{nn}_Hold", root, T(*(-into * 80 + Z * 12)) @ rest, 2, "ARROWS")
    trigger(f"Trigger_{nn}", root, deck @ T(0, BAY[2] / 2, 3.5), (BAY[0] - .6, BAY[2] - .6, 6.6))
    for k, p in enumerate(PAD):
        q = deck.inverted() @ (rest @ p)
        for s in (-1, 1):
            ab = f"{k + 1}{'A' if s < 0 else 'B'}"
            c = new_empty(f"{tag}_Clamp_{ab}", root, deck @ T(q.x + s * .62, q.y, .04), .3)
            bm = bmesh.new()
            box(bm, T(0, 0, .07), (.30, .5, .14), SILVER)
            box(bm, T(-s * .16, 0, .17), (.36, .42, .06), PLUM)
            box(bm, T(s * .02, 0, .21), (.1, .3, .04), LIGHT, False)
            finish(bm, f"{tag}_ClampJaw_{ab}", c)
            p0 = c.matrix_basis.translation.copy()
            keys(f"{tag}_Clamps", c, "location", [(1, tuple(p0)), (30, tuple(p0 - deck.col[0].xyz * s * .27))])
hollow("Core", root, core, [(d, (-7.2, 7.2, -4, BAY[2], 0, 7.2)) for d in decks] + lock_rooms(ROOMS["Airlock_01"]) + lock_rooms(ROOMS["Airlock_02"]))
collision("Tower", root, [p for _, p in tower.verts])

# ================================================================ under the keel: cargo racks, crane and the reactor
KZ = -36.0
bm = bmesh.new()
for x in (-15, -5, 5, 15):
    rod(bm, (x, -34, KZ - 11), (x, 14, KZ - 11), .35, SILVER, 8)
    for y in (-34, -22, -10, 2, 14):
        rod(bm, (x, y, KZ + 1), (x, y, KZ - 11), .4, BLACK, 8)
        if y < 14:
            rod(bm, (x, y, KZ - 1), (x, y + 12, KZ - 11), .18, SILVER, 6)
for y in (-34, -22, -10, 2, 14):
    rod(bm, (-15, y, KZ - 11), (15, y, KZ - 11), .3, SILVER, 8)
for x in (-16.4, 16.4):
    box(bm, T(x, -10, KZ - 1.0), (.8, 50, .9), PLUM)
    box(bm, T(x, -10, KZ - 1.6), (.3, 48, .14), LIGHT)
finish(bm, "CargoRacks", root)
bm = bmesh.new()
box(bm, Matrix(), (2.6, 7.4, 2.6), PLUM)
for y in (-3.6, -1.2, 1.2, 3.6):
    box(bm, T(0, y, 0), (2.72, .22, 2.72), SILVER)
box(bm, T(0, -3.74, -.2), (1.9, .08, 1.7), BLACK)
box(bm, T(.7, -3.79, .75), (.5, .06, .16), LIGHT)
crate = finish(bm, "Container", None)
crate_mesh = crate.data
bpy.data.objects.remove(crate)
k_ = 0
r2 = random.Random(5)
for x in (-11.6, -8.4, -1.6, 1.6, 8.4, 11.6):
    for y in (-28, -16, -4, 8):
        for z in (-9.3, -6.5):
            if r2.random() < .72:
                k_ += 1
                place(crate_mesh, f"Container_{k_:02d}", root, T(x, y, KZ + z) @ R(180 * r2.randint(0, 1), "Z"))
crane = new_empty("CargoCrane", root, T(0, -28, KZ - 1.9), 1)
bm = bmesh.new()
for y in (-.9, .9):
    box(bm, T(0, y, 0), (34, .5, .9), SILVER)
for x in (-16.4, 16.4):
    box(bm, T(x, 0, .1), (1.4, 3.2, 1.2), PLUM)
box(bm, T(5, 0, -.5), (2.6, 2.6, 1.0), PLUM)
box(bm, T(5, 0, -1.1), (.9, .9, .2), LIGHT)
finish(bm, "CargoCrane_Bridge", crane)
keys("Station_Idle", crane, "location", [(1, (0, -28, KZ - 1.9)), (30, (0, -28, KZ - 1.9)), (110, (0, 8, KZ - 1.9)), (150, (0, 8, KZ - 1.9)), (IDLE + 1, (0, -28, KZ - 1.9))])
bm = bmesh.new()
RE = T(2, 32, KZ + 2) @ R(180, "X")
hexr = lambda r, z, tw=0: [RE @ Vector((r * math.cos(math.radians(60 * i + tw)), r * .92 * math.sin(math.radians(60 * i + tw)), z)) for i in range(6)]
loft(bm, [hexr(14, 0), hexr(14, 5), hexr(10.5, 8)], PLUM)
for z in (9.0, 11.4, 13.8):
    loft(bm, [hexr(9.4, z - .7), hexr(10.2, z), hexr(10.2, z + .7), hexr(9.4, z + 1.2)], SILVER, False)
    loft(bm, [hexr(8.9, z + 1.2), hexr(8.9, z + 1.7)], DRIVE, False)
loft(bm, [hexr(8.6, 7), hexr(8.6, 17), hexr(5.5, 21), hexr(2.0, 22.5)], BLACK)
for i in range(6):
    a = math.radians(60 * i + 30)
    rod(bm, RE @ Vector((12 * math.cos(a), 11 * math.sin(a), 3)), RE @ Vector((9.4 * math.cos(a), 8.6 * math.sin(a), 16.5)), .4, SILVER, 8)
finish(bm, "Reactor", root)
collision("Reactor", root, hexr(14, 0) + hexr(14, 5) + hexr(9, 17) + hexr(2, 22.5))
collision("Cargo", root, [(x, y, z) for x in (-16.8, 16.8) for y in (-35, 15) for z in (KZ, KZ - 11.4)])

# ---- outer fittings: sensors, hatches, running lights, the slow listening head on the tower
bm = bmesh.new()
aperture(bm, tower.frame("Stbd", up17((-3, -10, 11))), [(-5.4, -1.5), (5.4, -1.5), (4.0, 1.5), (-4.0, 1.5)], 1.6)
aperture(bm, tower.frame("Port", up17((10, -10, 11))), [(-5.4, -1.5), (5.4, -1.5), (4.0, 1.5), (-4.0, 1.5)], 1.6)
aperture(bm, tower.frame("Brow", up17((4.6, -17, 11))), [(-5.0, -1.1), (5.0, -1.1), (3.8, 1.1), (-3.8, 1.1)], 1.4)
for shell, f, p in ((core, "ForeTop", (-6, -50, 22)), (core, "Top", (18, 10, 30)), (core, "Aft", (26, 58, 6)), (core, "Fore", (-28, -56, -4))):
    access_hatch(bm, shell.claim(f, p, 1.2, 1.4), 1.4, 2.0, 1)
for shell, f, p, m in ((tower, "Roof", up17((9, -4, 15)), RED), (tower, "Roof", up17((-.5, -4, 15)), GREEN), (core, "Keel", (-14, 30, -36), CABIN), (core, "Keel", (12, -40, -36), CABIN)):
    e = shell.frame(f, p)
    turned(bm, e, ((0, .7), (.25, .7), (.25, .45)), SILVER, 12, False)
    turned(bm, e, ((.1, .45), (.4, .38), (.5, .15)), m, 12)
finish(bm, "OuterFittings", root)
head_f = tower.frame("Roof", up17((3.6, -6, 15)))
bm = bmesh.new()
turned(bm, head_f, ((-.4, 2.0), (.5, 2.0), (.9, 1.3), (1.6, 1.1)), SILVER, 20)
finish(bm, "ListeningMast", root)
head = new_empty("ListeningHead", root, head_f @ T(0, 0, 1.6), 1)
bm = bmesh.new()
loft(bm, [[Vector((x * w, y * d, z)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z, w, d in ((0, 1.2, 1.2), (.7, 4.6, 1.3), (1.6, 4.2, 1.0), (2.1, 1.6, .5))], PLUM)
box(bm, T(0, -1.18, 1.1), (7.4, .16, .3), LIGHT)
box(bm, T(0, 1.18, 1.1), (7.4, .16, .3), GLASS)
hd = finish(bm, "ListeningHead_Bar", head)
keys("Station_Idle", hd, "rotation_euler", [(1, (0, 0, 0)), (61, (0, 0, math.pi / 2)), (121, (0, 0, math.pi)), (181, (0, 0, math.pi * 1.5)), (IDLE + 1, (0, 0, math.tau))], "LINEAR")

# ================================================================ export
ALL = [root, *root.children_recursive]
assert "SHIP_FAST" in os.environ or not Shell.misfit
unwrap(ALL)
bpy.context.view_layer.update()
REST = {o: o.matrix_basis.copy() for o in ALL}
for c in CLIPS:
    make_track(c, REST)
scene.frame_start, scene.frame_end = 1, IDLE + 1
scene.frame_set(1)
clash = {}
for o in SHIP_OBS:                                   # the station needs the plain names for its own export
    o.name = "Visitor_" + o.name
for o in ALL:
    if "." in o.name:
        clash[o.name] = o.name.split(".")[0]
        o.name = o.name.split(".")[0]
for o in ALL:
    if o.type == "MESH" and o.data.users == 1:
        o.data.name = o.name
export("quiet_address.glb", ALL, REST)
seen = [o for o in ALL if o.type == "MESH" and not o.name.startswith(HIDDEN[:2])]
pts_all = bounds(seen)
print("SIZE", [(round(min(p[i] for p in pts_all), 1), round(max(p[i] for p in pts_all), 1)) for i in range(3)])
print("TRIANGLES", count_tris(seen), "collision", count_tris(ALL) - count_tris(seen), "materials", len({m.name for o in seen for m in o.data.materials}), "parts", len(ALL), "clips", clip_lengths())
stamp("exported")


# ================================================================ checks against the real ship
def tree_of(obs):
    vs, fs, who = [], [], []
    for o in obs:
        if o.type == "MESH":
            b0 = len(vs)
            m = o.matrix_world
            vs += [m @ v.co for v in o.data.vertices]
            for p in o.data.polygons:
                fs.append(tuple(i + b0 for i in p.vertices))
                who.append(o.name)
    return BVHTree.FromPolygons(vs, fs), who


def pose_clips(*names):
    show(REST, *names)
    for o in ALL:
        if o.animation_data:
            o.update_tag()
    scene.frame_set(1)
    scene.frame_set(120)
    bpy.context.view_layer.update()


sample = [Vector(v) for v in sv[::7]]
settle(REST)
stat, who = tree_of(seen)
for name, M in BERTHS:
    gaps = []
    for off in (0, 10, 25, 45, 70, 100, 135):
        near = min(((stat.find_nearest(M @ (p + Y * off))[3:] or (99,))[0], stat.find_nearest(M @ (p + Y * off))[2]) for p in sample)
        hit = stat.overlap(BVHTree.FromPolygons([M @ (p + Y * off) for p in sv], sf))
        gaps.append((off, round(near[0], 1), who[near[1]], len(hit)))
    print("SWEEP", name, gaps)
settle(REST, "Berth_01_Clamps", "Berth_02_Clamps", "Berth_01_Gangway_Extend", "Berth_02_Gangway_Extend", "Berth_01_ServiceArms", "Berth_02_ServiceArms")
stat, who = tree_of(seen)
for i, (name, M) in enumerate(BERTHS):
    hit = stat.overlap(BVHTree.FromPolygons([M @ p for p in sv], sf))
    print("DOCKED", name, "faces inside the ship", {who[a]: sum(who[q[0]] == who[a] for q in hit) for a, _ in hit})
    inv, deep = M.inverted(), {}
    for part in {who[a] for a, _ in hit}:            # how far the touching parts reach behind the ship's skin
        ob = bpy.data.objects[part]
        for v in ob.data.vertices:
            p = inv @ (ob.matrix_world @ v.co)
            near, n_, _, dist = SHIP_TREE.find_nearest(p)
            if (p - near).dot(n_) < 0:
                deep[part] = max(deep.get(part, 0), dist)
    print("  DEPTH", name, {k: round(v, 2) for k, v in sorted(deep.items())})
    g = bpy.data.objects[f"Gangway_{i + 1:02d}"].matrix_world
    reach = (g.translation - M @ PORT).length
    print("  gangway face to Port_01", round(reach, 3), "m, facing", round((-(g.col[1].xyz)).dot(M.col[0].xyz), 3))
stamp("checked")
STRAY = [n for i, (n, M) in enumerate(BERTHS) if (bpy.data.objects[f"Gangway_{i + 1:02d}"].matrix_world.translation - M @ PORT).length > .05]
print("GANGWAYS MATE" if not STRAY else f"PROBLEM gangway misses the port at {STRAY}")

# ================================================================ presentation
LIGHTS, cam = space_scene()
cam.data.clip_end = 9000
for o in ALL + SHIP_OBS:
    if plain(o).replace("Visitor_", "").startswith(HIDDEN[:2] + ("Icosphere",)):
        o.hide_render = True
for name, M in BERTHS:
    for y in (-40, -8, 24, 50):
        lamp(f"{name} lamp", M @ Vector((17, y, 24)), 9000, (1, .80, .70), 1.5)
    for y in (-30, 10, 40):
        lamp(f"{name} low lamp", M @ Vector((-26, y, -6)), 4500, (1, .42, .62), 1.5)
    lamp(f"{name} control lamp", control[name] @ Vector((0, 0, -3)), 500, (1, .78, .58), .5)
for d in decks:
    for x in (-4.5, 4.5):
        for y in (5, 12):
            lamp("Bay lamp", d @ Vector((x, y, 5.6)), 1400, (1, .72, .5))
for y in (-25, 5):
    lamp("Cargo lamp", (0, y, KZ - 15), 9000, (1, .75, .62), 2)
kids = [o for o in SHIP_OBS if o.parent is None]
home = {o: o.matrix_world.copy() for o in kids}
second = {}
for o in SHIP_OBS:                                   # a second visiting ship sharing the meshes
    c = o.copy()
    c.animation_data_clear()
    scene.collection.objects.link(c)
    second[o] = c
for o, c in second.items():
    c.parent = second.get(o.parent)
    c.matrix_parent_inverse = o.matrix_parent_inverse.copy()
VISIT = [SHIP_OBS, list(second.values())]
for (_, M), group in zip(BERTHS, VISIT):
    for o in group:
        if o.parent is None:
            o.matrix_world = M @ o.matrix_world
hide0 = {o: o.hide_render for g in VISIT for o in g}


def ships(*on):
    for i, g in enumerate(VISIT):
        for o in g:
            o.hide_render = hide0[o] or i not in on


bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "quiet_address.blend"))
want = lambda n: not ASKED or n in ASKED
DOCKED = [f"{n}_{c}" for n, _ in BERTHS for c in ("Clamps", "Gangway_Extend", "ServiceArms")]


BASE_ = {o: o.data.energy for o in LIGHTS}


def view(name, clips, on, d=None, up=Z, fill=.92, pts=None, eye=None, at=None, lens=50):
    if not want(name):
        return
    pose_clips("Station_Idle", *clips)
    scene.frame_set(100)
    ships(*on)
    cam.data.lens = lens
    if d is not None:
        shoot(cam, LIGHTS, d, up, fill, pts or pts_all)
    else:
        shoot(cam, LIGHTS, eye - at, Z, fill, pts_all)
        cam.matrix_world = basis((at - eye).cross(Z), eye - at, eye)
    for o, k in zip(LIGHTS, (.9, .09, .5) if name == "15_station_hero" else (1, 1, 1)):     # edge light rakes the low cloaks: soften it
        o.data.energy = BASE_[o] * k
    render(name)
    stamp(name)


BAYS = ("CraftBay_01_Door_Open", "CraftBay_02_Door_Open")
view("15_station_hero", BAYS, (), (.55, -1, .52))
view("16_station_top", (), (), Z, Y)
view("17_station_docked", DOCKED, (0, 1), (-.62, 1, -.10), Z, .95)
view("18_station_berth", DOCKED, (0,), eye=M1 @ Vector((-20, 96, -16)), at=M1 @ Vector((6, 0, 4)), lens=30)
view("test_under", BAYS, (0, 1), (.5, -.9, -.75))
view("test_clamps", DOCKED, (0,), eye=M1 @ Vector((20, 50, 11)), at=M1 @ Vector((19, 20, -1)), lens=20)
if want("61_civilians_home"):                        # the resident brings stores in from the craft bay
    with bpy.data.libraries.load(os.path.join(HERE, "civilians", "selvane_civilians.blend")) as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith(("resident_Selvane",))]
    rig = next(o for o in dst.objects if o.type == "ARMATURE")
    for o in dst.objects:
        scene.collection.objects.link(o)
    rig.animation_data_clear()
    home_deck = decks[0]
    rig.matrix_world = home_deck @ T(4.35, 12.35, .045) @ R(16, "Z")
    for pb in rig.pose.bones:
        pb.rotation_mode, pb.rotation_quaternion, pb.location = "QUATERNION", (1, 0, 0, 0), (0, 0, 0)

    def bend(bone, *turns):
        pb = rig.pose.bones[bone]
        rest, q = pb.bone.matrix_local.to_quaternion(), Matrix.Identity(3).to_quaternion()
        for axis, deg in turns:
            q = R(deg, axis).to_quaternion() @ q
        pb.rotation_quaternion = rest.inverted() @ q @ rest
    for tag, sx in (("L", 1), ("R", -1)):
        bend(f"upper_arm_{tag}", ("Y", sx * 34), ("X", -6))
        bend(f"forearm_{tag}", ("X", -72), ("Z", -sx * 8))
        bend(f"fingers_{tag}", ("Y", sx * 14))
    bend("thigh_L", ("X", -16))
    bend("shin_L", ("X", 6))
    bend("foot_L", ("X", 10))
    bend("thigh_R", ("X", 12))
    bend("shin_R", ("X", 14))
    bend("foot_R", ("X", -20))
    bend("head", ("X", 3), ("Z", -14))
    bpy.context.view_layer.update()
    seen_ = bpy.context.evaluated_depsgraph_get()
    low_ = min((home_deck.inverted() @ o.matrix_world @ v.co).z for o in dst.objects if o.type == "MESH" for v in o.evaluated_get(seen_).data.vertices)
    print("RESIDENT feet above the deck plates before the fix, m", round(low_ - .042, 3))
    rig.matrix_world = Matrix.Translation(home_deck.col[2].xyz * (.042 - low_)) @ rig.matrix_world
    bpy.context.view_layer.update()
    l_, r_ = [rig.matrix_world @ rig.pose.bones[f"hand_{t}"].tail for t in "LR"]
    m_ = rig.matrix_world.normalized()
    m_.translation = (l_ + r_) / 2 + Z * .03
    crate, w_ = bmesh.new(), (l_ - r_).length - .055
    box(crate, m_, (w_, .30, .22), PLUM)
    for x_ in (-.3, .3):
        box(crate, m_ @ T(x_ * w_, 0, 0), (.035, .312, .232), SILVER)
    box(crate, m_ @ T(0, -.153, .02), (.10, .008, .05), LIGHT)
    finish(crate, "PictureCrate", None)
    for q_, e_, c_ in (((3.0, 9.4, 3.0), 95, (1, .84, .72)), ((6.0, 10.6, 3.2), 60, (1, .80, .78)), ((3.6, 13.8, 2.9), 40, (1, .5, .72))):
        lamp("Bay lamp", home_deck @ Vector(q_), e_, c_, .6)
    cam.data.clip_start = .05
    view("61_civilians_home", (), (), eye=home_deck @ Vector((3.1, 8.9, 1.62)), at=home_deck @ Vector((4.55, 12.6, 1.12)), lens=27)
print("BUILD OK")
