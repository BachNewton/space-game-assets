"""Builds the Foregone Conclusion's energy effects and torpedo, then the combat and formation pictures.

Run:  python ..\\tools\\run_blender.py build_effects.py   optional: --only 21_combat (or none)  --out DIR  --draft
Writes effects/beam.glb, torpedo.glb, tractor_beam.glb, shield.glb. Needs foregone_conclusion.glb.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hull import *  # noqa: E402,F403

ONLY, OUT = options(sys.argv)
scene = start()
os.makedirs(os.path.join(HERE, "effects"), exist_ok=True)


def veil(name, glow, alpha, color=SIGNAL):
    m = material(name, color, 0, .6, glow)
    m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = alpha
    m.surface_render_method = "BLENDED"
    MATS.append(m)
    return len(MATS) - 1


def tube(bm, radii, ys, mat, seg=16, star=0.0):
    rings = [[Vector((r * (1 + star * math.cos(4 * a)) * math.cos(a), y, r * (1 + star * math.cos(4 * a)) * math.sin(a))) for a in [2 * math.pi * k / seg for k in range(seg)]] for r, y in zip(radii, ys)]
    skin(bm, rings, mat, smooth=True)


def ship_in():
    had = set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "foregone_conclusion.glb"))
    new = [o for o in scene.objects if o not in had]
    for o in new:
        if is_helper(o):
            o.hide_render = True
        if o.animation_data:
            o.animation_data.action = None
            for t in o.animation_data.nla_tracks:
                t.mute = True
    return new


# ---------------------------------------------------------------- beam: a hard square-cut core with four rails of light round it
beam = empty("Beam", .3)
bm = bmesh.new()
tube(bm, (.16, .16), (0, -1), veil("Beam core", 4, 1, (.72, 1, .20)), 12)
finish(bm, "BeamCore", beam)
bm = bmesh.new()
tube(bm, (.42, .42), (0, -1), veil("Beam sheath", 2.2, .30), 16, .22)
tube(bm, (.75, .75), (0, -1), veil("Beam haze", 1.4, .08), 16)
finish(bm, "BeamSheath", beam)

# ---------------------------------------------------------------- torpedo: "Notice", a sealed dart in two halves of lacquered case
torp = empty("Torpedo", .5)
bm = bmesh.new()
m = frame((0, 2.0, 0), -Y, Z)
turned(bm, m, [(.36, 0), (.42, .3), (.42, 2.7), (.34, 3.3), (.18, 3.75), (.06, 3.95)], [SLATE, GRAPH, SLATE, STEEL, STEEL], 20, smooth=True)
for k in range(2):                                                             # case halves with a burning seam between
    r = m @ Matrix.Rotation(math.pi * k, 4, "Z")
    lps = []
    for q, w, g in ((.55, .7, .46), (.7, 1, .50), (2.2, 1, .50), (2.75, .55, .455)):
        a = [math.radians(-78 * w + 156 * w * i / 8) for i in range(9)]
        lps.append([r @ Vector((g * math.sin(t), g * math.cos(t), q)) for t in a] + [r @ Vector((.40 * math.sin(t), .40 * math.cos(t), q)) for t in a[::-1]])
    skin(bm, lps, SHELL if k else VIOLET, smooth=True)
for sx in (-1, 1):
    plate(bm, frame((sx * .42, .55, 0), sx * X, Y), 0, 0, .10, 1.5, .03, CORE, .01, base=-.02)
for k in range(4):                                                             # steering vanes
    r = m @ Matrix.Rotation(math.pi / 4 + k * math.pi / 2, 4, "Z")
    skin(bm, [[r @ Vector((x, y, z)) for y, z in ((.36, .08), (.60, .0), (.60, .30), (.36, .62))] for x in (-.018, .018)], STEEL)
turned(bm, frame((0, 2.0, 0), Y, Z), [(.32, -.05), (.32, .10), (.25, .10), (.20, -.02)], [STEEL, STEEL, SOOT], 16, caps=(GRAPH, CORE))
plate(bm, frame((0, .8, .50), Z, -Y), 0, 0, .10, .34, .02, PALE, .003, base=-.02)
finish(bm, "TorpedoBody", torp)
empty("Exhaust", .4, torp, (0, 2.12, 0), (0, 0, math.pi))

# ---------------------------------------------------------------- tractor beam: nested rings of light that open away from the ship
trac = empty("TractorBeam", .3)
bm = bmesh.new()
rows = 14
outer = veil("Tractor cone", 1.0, .10, (.42, .95, .10))
rings_ = veil("Tractor rings", 1.6, .34, (.42, .95, .10))
for r0, r1, mat in ((.10, .34, outer), (.05, .20, outer)):
    tube(bm, (r0, r1), (0, -1), mat, 24)
finish(bm, "TractorCone", trac)
bm = bmesh.new()
for i in range(7):
    q = .08 + i * .14
    r = .10 + .24 * q
    turned(bm, frame((0, -q, 0), -Y, Z), [(r, 0), (r, .012), (r - .022, .012), (r - .022, 0)], rings_, 24)
finish(bm, "TractorRings", trac)

# ---------------------------------------------------------------- shield: a skin that follows the hull, currents running aft
ship = ship_in()
REST = rest_of(ship)
clips = sorted({t.name for o in ship if o.animation_data for t in o.animation_data.nla_tracks})
hull_pts = lambda some: [tuple(o.matrix_world @ v.co) for o in some if o.type == "MESH" and not is_helper(o) for v in o.data.vertices]
pts = hull_pts(ship)
for c in clips:                                                                # everything that opens or runs out, all the way through its travel
    movers = [o for o in ship if o.animation_data and any(t.name == c for t in o.animation_data.nla_tracks)]
    movers = {k for o in movers for k in (o, *o.children_recursive)}
    for f in (12, 24, 36, 48, 60, 72, 100, 120):
        pose(ship, REST, (c,), f)
        pts += hull_pts(movers)
pts = np.array(pts)
print("SHIELD fitted round clips", clips)
pose(ship, REST, ("Weapons_Deploy",), 100)
print("SHIP POINTS", len(pts), pts.min(0).round(1), pts.max(0).round(1))
NA, OFFSET = 36, 4.4
angs = np.linspace(0, 2 * np.pi, NA, endpoint=False)
sup = np.linspace(0, 2 * np.pi, 144, endpoint=False)


def outline(y, seg=angs, reach=4.0):
    """Distance from the axis to the skin, by angle, for the slice of ship near y."""
    q = pts[np.abs(pts[:, 1] - y) < reach]
    q = q[:, [0, 2]] if len(q) else np.zeros((1, 2))
    h = np.array([(q @ (math.cos(a), math.sin(a))).max() for a in sup]) + OFFSET
    h = np.maximum(h, 3.0)                                                     # the axis itself stays well inside, even where only the lances reach
    c = np.cos(seg[:, None] - sup[None])
    return np.min(np.where(c > .05, h[None] / np.maximum(c, .05), 1e9), axis=1)


Y0_, Y1_ = pts[:, 1].min(), pts[:, 1].max()
inner = np.concatenate([Y0_ + (Y1_ - Y0_) * np.linspace(0, 1, 21)])
rad = np.array([outline(y) for y in inner])
rad = (np.roll(rad, 1, 0) * 0 + rad + np.vstack([rad[:1], rad[:-1]]).clip(rad) + np.vstack([rad[1:], rad[-1:]]).clip(rad)) / 3      # smooth, never inward
ends = [(-1.0, .04), (-.92, .42), (-.6, .82)]
ys_ = [Y0_ + OFFSET * 1.25 * e for e, _ in ends] + list(inner) + [Y1_ - OFFSET * 1.25 * e for e, _ in ends[::-1]]
rad = np.vstack([rad[0] * k for _, k in ends] + [rad] + [rad[-1] * k for _, k in ends[::-1]])


def streams(h, w, seed):
    """Seamless currents drawn out along the ship and broken like overlapping plates: 0 to 1."""
    a, b, c = flow(h, w, 5, seed, 1.7), flow(h, w, 9, seed + 1, 1.5), flow(h, w, 26, seed + 2, 1.3)
    iy, ix = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
    b = b[(iy // 3) % h, (ix * 2 + (a * 18).astype(int)) % w]                  # stretched along the hull
    vein = np.exp(-(b / .20) ** 2)
    body = np.clip(.40 + .34 * a, 0, 1)
    return np.clip(.10 * body + .55 * vein * body ** 1.6 + .10 * np.clip(c, 0, 2) * vein, 0, 1)


flow_mat = energy("Shield flow", .008 + .26 * streams(512, 512, 31), 1.4)
gy, gx = np.meshgrid(np.linspace(0, 1, 256), np.linspace(0, 1, 512, endpoint=False), indexing="ij")
rim = np.exp(-((gx - .0) / .035) ** 2) + np.exp(-((gx - 1) / .035) ** 2) + np.exp(-((gx - .5) / .035) ** 2)
tips = np.exp(-((gy - .035) / .018) ** 2) + np.exp(-((gy - .965) / .018) ** 2)
edge_mat = energy("Shield edge", np.clip(.13 * rim * np.clip(gy * (1 - gy) * 14, 0, 1) + .10 * tips, 0, .3), 1.5)
shield = empty("Shield", 5)


def skin_of(name, grow, mat, step, repeat):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    idx = list(range(0, len(ys_), step)) + ([len(ys_) - 1] if (len(ys_) - 1) % step else [])
    ring = [[bm.verts.new((rad[i][k] * grow * math.cos(angs[k]), ys_[i] * (1 + (grow - 1) * .5), rad[i][k] * grow * math.sin(angs[k]))) for k in range(NA)] for i in idx]
    for i in range(len(idx) - 1):
        for k in range(NA):
            n = (k + 1) % NA
            f = bm.faces.new((ring[i][k], ring[i][n], ring[i + 1][n], ring[i + 1][k]))
            f.material_index, f.smooth = mat, True
            v0, v1 = [(ys_[idx[q]] - ys_[0]) / (ys_[-1] - ys_[0]) for q in (i, i + 1)]
            for l, (a, b) in zip(f.loops, ((k / NA, v0), ((k + 1) / NA, v0), ((k + 1) / NA, v1), (k / NA, v1))):
                l[uv].uv = (a * repeat[0], b * repeat[1])
    return finish(bm, name, shield)


sf = skin_of("ShieldFlow", 1.0, flow_mat, 1, (2, 1))
se = skin_of("ShieldEdge", 1.012, edge_mat, 2, (1, 1))
t = trees([sf])[0][1]
gap = [t.find_nearest(Vector(p))[3] for p in pts[::9]]
center = Vector((0, 0, 0))
out_ = sum(1 for p in pts[::9] if t.ray_cast(center, (Vector(p) - center).normalized(), (Vector(p) - center).length)[0] is not None)
print("SHIELD CHECK gap min", round(min(gap), 2), "median", round(float(np.median(gap)), 2), "points outside", out_)
for top, fn in ((beam, "beam"), (torp, "torpedo"), (trac, "tractor_beam"), (shield, "shield")):
    unwrap([o for o in top.children_recursive if o.type == "MESH"])
    print("EFFECT", fn, tri_count(top))
    export(top, f"effects/{fn}.glb")

# ---------------------------------------------------------------- pictures
cam = camera_and_look()
starfield()
suns()
fx_objs = [o for top in (beam, torp, trac, shield) for o in top.children_recursive]
for o in fx_objs:
    o.hide_render = True
top = next(o for o in ship if o.name == "ForegoneConclusion")


def show(o, m):
    c = o.copy()
    scene.collection.objects.link(c)
    c.parent = None
    c.matrix_world, c.hide_render = m, False
    return c


extra = []
if not ONLY or "21_combat" in ONLY:
    for s in (1, -1):
        for o in beam.children:
            extra.append(show(o, Matrix.Translation((s * LANCE[0], -57.6, LANCE[1])) @ Matrix.Diagonal((1.9, 230, 1.9, 1))))
    for x, y in ((-1.65, -92), (4.6, -74)):
        for o in torp.children:
            if o.type == "MESH":
                extra.append(show(o, Matrix.Translation((x, y, -3.7)) @ Matrix.Diagonal((1.0, 1.0, 1.0, 1))))
        for o in beam.children:                                                # drive plume, for the picture only
            extra.append(show(o, Matrix.Translation((x, y + 14, -3.7)) @ Matrix.Diagonal((.8, 11.8, .8, 1))))
    for o in shield.children:
        extra.append(show(o, Matrix()))
    cam.data.lens = 50
    aim(cam, (98, -138, 50), (0, -20, -2))
    shoot(OUT, "21_combat")
    for o in extra:
        bpy.data.objects.remove(o)
if not ONLY or "30_formation" in ONLY:
    parts = [(o, o.matrix_world.copy()) for o in ship if o.type == "MESH" and not o.hide_render]
    for at, roll, yaw in (((-66, 74, 10), -10, 2), ((70, 82, -14), 10, -2), ((-138, 160, 24), -16, 4), ((146, 172, -30), 16, -4)):
        m = Matrix.Translation(at) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(roll), 4, "Y")
        for o, w in parts:
            show(o, m @ w)
    top.rotation_mode = "XYZ"
    cam.data.lens = 46
    aim(cam, (118, -236, 96), (-12, 44, -4))
    shoot(OUT, "30_formation")
