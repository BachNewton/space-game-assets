"""Cuts battle damage into the finished Oathkeeper's Anvil.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_damage.py
      optional, after `--`: --only 31_damaged, --out DIR, --draft

Reads oathkeepers_anvil.glb. Writes damage/oathkeepers_anvil_damaged.glb (same origin, scale and part names as the ship, so the game
can swap one for the other; no clips), damage/oathkeepers_anvil_wreck.glb (Piece_01 to Piece_06, each with its own pivot and collision,
placed where they sat in the whole ship) and renders 31 and 32.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *  # noqa: E402,F403
from mathutils import noise  # noqa: E402

ONLY, OUT = options(sys.argv)
scene = start()
CHAR = len(MATS)
MATS.append(material("Charred metal", (.016, .013, .012), .1, .9))
GLOWS = ("Cabin light", "Signature ember", "Radiator ember", "Running light red", "Running light green")
rnd = random.Random(12)
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "oathkeepers_anvil.glb"))
ship_root = next(o for o in scene.objects if o.parent is None)
for o in list(scene.objects):
    if o.animation_data:
        o.animation_data_clear()
bpy.context.view_layer.update()
LOOKUP = {m.name: i for i, m in enumerate(MATS)}
parts = [o for o in scene.objects if o.type == "MESH" and not is_helper(o) and not o.name.startswith(("BayField", "AirlockPlug"))]
whole = trees(parts)


def world_mesh(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.transform(o.matrix_world)
    names = [m.name.split(".")[0] for m in o.data.materials]
    for f in bm.faces:
        f.material_index = LOOKUP.get(names[f.material_index], SOOT)
    return bm


def first_hit(p, d, far=60):
    best = None
    for _, t in whole:
        h = t.ray_cast(p, d, far)
        if h[0] is not None and (best is None or h[3] < best):
            best = h[3]
    return best


def guts(bm, fr, us, vs, inside, depth=6.5, cell=2.2, start_=0.0):
    """Decks, frames, pipes and a closing bulkhead behind a torn opening. fr looks into the ship along +Z."""
    nu, nv = int((us[1] - us[0]) / cell), int((vs[1] - vs[0]) / cell)
    ok = {(i, j) for i in range(nu) for j in range(nv) if inside(us[0] + (i + .5) * cell, vs[0] + (j + .5) * cell)}
    box = lambda u0, u1, v0, v1, d0, d1, m: skin(bm, [[fr @ Vector(p) for p in ((u0, v0, d), (u1, v0, d), (u1, v1, d), (u0, v1, d))] for d in (d0, d1)], m)
    for i, j in ok:
        u, v = us[0] + i * cell, vs[0] + j * cell
        box(u, u + cell, v, v + cell, start_ + depth, start_ + depth + .25, SOOT)
        if j % 2 == 0:                                                         # deck, bitten off at the torn edge
            box(u, u + cell, v, v + .28, start_ + rnd.uniform(-.2, 2.0), start_ + depth, SCORCH)
        if i % 2 == 0:                                                         # frame
            box(u, u + .32, v, v + cell, start_ + rnd.uniform(.4, 1.0), start_ + rnd.uniform(1.6, 2.2), ASH)
        if rnd.random() < .55:                                                 # pipes and cable runs, snapped at different lengths
            a, b = u + rnd.uniform(.3, cell - .3), v + rnd.uniform(.5, cell - .2)
            rod(bm, fr @ Vector((a, b, start_ + rnd.uniform(-1.2, 1.4))), fr @ Vector((a + rnd.uniform(-.3, .3), b, start_ + depth)), rnd.uniform(.08, .20), rnd.choice((BRASS, OX, SOOT, ASH)), 6)
        if rnd.random() < .14:                                                 # something is still burning
            box(u + .4, u + cell - .4, v + .5, v + .9, start_ + depth - .3, start_ + depth - .1, CORE)
        elif rnd.random() < .3:
            box(u + .3, u + 1.6, v + .3, v + 1.5, start_ + depth - 1.6, start_ + depth, rnd.choice((OX, SCORCH, IRON)))
    return len(ok)


# ---------------------------------------------------------------- damaged ship
def breach(p_out, toward, a, b):
    """Finds the skin under a blow and returns (frame looking inward, half width, half height)."""
    d = Vector(toward).normalized()
    c = Vector(p_out) + d * first_hit(Vector(p_out), d, 200)
    return frame(c, d, Z if abs(d.z) < .8 else Y), a, b


WOUNDS = [breach((60, 27, 5), (-1, 0, -.02), 9.5, 6.0), breach((40, -39, 34), (-.75, .05, -.62), 6.5, 4.6), breach((-60, 4, 21), (1, .05, -.12), 7.0, 4.0), breach((9, 34, 80), (-.1, 0, -1), 5.0, 6.0)]
DEEP = 5.0
rims = []
for fr, a, b in WOUNDS:                                                        # ragged outline: eleven planes at uneven distances
    rims.append([(t, rnd.uniform(.72, 1.12)) for t in [2 * math.pi * (k + rnd.uniform(-.25, .25)) / 11 for k in range(11)]])


def inside_wound(i, p, grow=1.0, deep=DEEP):
    fr, a, b = WOUNDS[i]
    q = fr.inverted() @ p
    return -6 < q.z < deep and all((q.x / a) * math.cos(t) + (q.y / b) * math.sin(t) < r * grow for t, r in rims[i])


SPREAD = 2.3                                                                   # soot ends this many hole radii out


def soot_reach(i, p):
    """Distance from a hole's centre in hole radii: 1 at the torn edge. Points well above or below the skin are out of reach."""
    fr, a, b = WOUNDS[i]
    q = fr.inverted() @ p
    return max(max((q.x / a) * math.cos(t) + (q.y / b) * math.sin(t) - r for t, r in rims[i]) + 1, 1 + max(0, abs(q.z) - 5) * .4)


def paint_soot(o):
    """Vertex colour that multiplies the paint: near black at a torn edge, streaked, gone at SPREAD."""
    dark = .62 if o.name.startswith("BreachStructure") else .07                 # decks and pipes inside stay readable
    at = o.data.color_attributes.new("Soot", "FLOAT_COLOR", "POINT")
    for v, c in zip(o.data.vertices, at.data):
        p, keep = o.matrix_world @ v.co, 1.0
        for i, (fr, a, b) in enumerate(WOUNDS):
            q = fr.inverted() @ p
            streak = .28 * noise.noise(Vector((math.atan2(q.y / b, q.x / a) * 3.2, i * 7.0, 0))) + .12 * noise.noise(p * .45)
            t = min(max((soot_reach(i, p) - 1) / (SPREAD - 1) + streak * min(1, max(0, soot_reach(i, p) - 1) * 3), 0), 1)
            keep = min(keep, dark + (1 - dark) * t * t * (3 - 2 * t))
        c.color = (keep, keep, keep, 1)
    o.data.color_attributes.active_color = at


damaged = empty("OathkeepersAnvilDamaged", 5)
for o in parts:
    bm = world_mesh(o)
    for i, (fr, a, b) in enumerate(WOUNDS):
        c = fr.translation
        near = [f for f in bm.faces if (f.calc_center_median() - c).length < max(a, b) * 1.9 + math.sqrt(f.calc_area())]
        if not near:
            continue
        m3 = fr.to_3x3()
        for t, r in rims[i]:
            n = Vector((math.cos(t) / a, math.sin(t) / b, 0))
            geo = [f for f in near if f.is_valid]
            geo = geo + list({e for f in geo for e in f.edges}) + list({v for f in geo for v in f.verts})
            out = bmesh.ops.bisect_plane(bm, geom=geo, plane_co=c + m3 @ (n.normalized() * (r / n.length)), plane_no=m3 @ n.normalized(), dist=1e-4)
            near = [g for g in out["geom"] if isinstance(g, bmesh.types.BMFace)]
        kill = [f for f in near if f.is_valid and inside_wound(i, f.calc_center_median(), 1.001)]
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        for _ in range(3):                                                     # fine enough skin round the hole to carry the soot's fade
            big = [f for f in bm.faces if f.calc_area() > 3 and any(soot_reach(i, v.co) < SPREAD for v in f.verts)]
            if not big:
                break
            tri = bmesh.ops.triangulate(bm, faces=big)["faces"]
            bmesh.ops.subdivide_edges(bm, edges=[e for e in {e for f in tri for e in f.edges} if e.calc_length() > 2.2], cuts=1)
    for f in bm.faces:                                                         # systems that have gone dark
        name = MATS[f.material_index].name
        p = f.calc_center_median()
        if name in GLOWS and (o.name.startswith(("DriveGlow_Port", "ChargeCoil_1", "ChargeCoil_3")) or (name == "Cabin light" and (p.x > 0 or rnd.random() < .35)) or (name in ("Signature ember", "Radiator ember") and p.x > 0 and p.y > 8 and p.z < 15)):
            f.material_index = SOOT
    if not bm.faces:
        bm.free()
        continue
    ob = finish(bm, o.name + "_dmg", damaged)
    k = next((k for k, tag in enumerate(("ArmourModule_Port_R1_3", "ArmourModule_Port_R2_7", "ThrottleVane_Port_2", "FieldRam_3", "ArmourModule_Stbd_R1_2")) if o.name == tag), None)
    if k is not None:                                                          # shaken loose on their mounts
        c = sum((Vector(q) for q in ob.bound_box), Vector()) / 8
        ob.data.transform(Matrix.Translation((c.x * .06 if k != 3 else 0, 0, -.5 if k != 3 else .35)) @ Matrix.Translation(c) @ Matrix.Rotation((.16, -.20, .3, .07, .15)[k], 4, "X") @ Matrix.Translation(-c))
bm = bmesh.new()
for i, (fr, a, b) in enumerate(WOUNDS):
    n = guts(bm, fr, (-a * 1.2, a * 1.2), (-b * 1.2, b * 1.2), lambda u, v, i=i, fr=fr: inside_wound(i, fr @ Vector((u, v, 0)), 1.12), DEEP - .6, 1.5, .9)
    print("CHECK wound", i + 1, "at", [round(q, 1) for q in fr.translation], "structure cells", n)
    for k in range(9):                                                         # curled plate edges round the hole
        t, r = rims[i][k]
        p = Vector((math.cos(t) * a * r * .97, math.sin(t) * b * r * .97, 0))
        w = Vector((-math.sin(t) * a, math.cos(t) * b, 0)).normalized() * rnd.uniform(.5, 1.1)
        o_ = Vector((math.cos(t), math.sin(t), 0)) * -rnd.uniform(.3, .9)
        z_ = Vector((0, 0, -rnd.uniform(.5, 1.3)))
        skin(bm, [[fr @ q for q in (p - w, p + w, p + w + Vector((0, 0, .18)), p - w + Vector((0, 0, .18)))], [fr @ q for q in (p - w * .4 + o_ + z_, p + w * .5 + o_ + z_, p + w * .5 + o_ + z_ + Vector((0, 0, .1)), p - w * .4 + o_ + z_ + Vector((0, 0, .1)))]], CHAR)
finish(bm, "BreachStructure", damaged)
for o in [o for o in scene.objects if o.type == "MESH" and o.name.startswith("Collision_") and o.parent and o.name.split(".")[0] not in ("",)]:
    me = o.data.copy()
    me.transform(o.matrix_world)
    c = bpy.data.objects.new(o.name.replace("Collision_", "Collision_Dmg_"), me)
    scene.collection.objects.link(c)
    c.parent, c.hide_render = damaged, True
for i, (fr, a, b) in enumerate(WOUNDS):
    empty(f"Breach_{i + 1:02d}", 2, damaged, fr.translation, (-(fr.to_3x3() @ Z)).to_track_quat("-Y", "Z").to_euler())
unwrap([o for o in damaged.children_recursive if o.type == "MESH" and not o.data.uv_layers])


def redo_uv(top):
    """Cut meshes keep the ship's UVs; faces added since get their own, so every face is mapped."""
    print("CHECK meshes without UVs:", [o.name for o in top.children_recursive if o.type == "MESH" and not o.data.uv_layers] or "none")


redo_uv(damaged)
for o in damaged.children_recursive:
    if o.type == "MESH" and not is_helper(o):
        paint_soot(o)

# ---------------------------------------------------------------- wreck: six pieces
CUT = {"prow": (Vector((0, -29, 0)), Vector((.12, 1, .16))), "waist": (Vector((0, 11, 0)), Vector((-.16, 1, -.10))), "keel": (Vector((.8, 0, 0)), Vector((1, .05, .10))), "drive": (Vector((0, 0, 16.6)), Vector((.03, .10, 1)))}
P = lambda k, s: (CUT[k][0], CUT[k][1].normalized() * s)                         # half space: keep the side the normal points to
PIECES = [("prow", [P("prow", -1)]), ("mid port", [P("prow", 1), P("waist", -1), P("keel", 1), P("drive", -1)]), ("mid starboard", [P("prow", 1), P("waist", -1), P("keel", -1), P("drive", -1)]),
          ("stern port", [P("waist", 1), P("keel", 1), P("drive", -1)]), ("stern starboard", [P("waist", 1), P("keel", -1), P("drive", -1)]), ("drive and citadel crown", [P("prow", 1), P("drive", 1)])]
everything = bmesh.new()
for o in parts:
    tmp = world_mesh(o)
    me = bpy.data.meshes.new("t")
    tmp.to_mesh(me)
    tmp.free()
    everything.from_mesh(me)
    bpy.data.meshes.remove(me)
for f in everything.faces:
    if MATS[f.material_index].name in GLOWS and rnd.random() < .93:
        f.material_index = SOOT
base = bpy.data.meshes.new("whole")
everything.to_mesh(base)
everything.free()
solid_ = lambda p: all((first_hit(p, s * ax) is not None) for ax in (X, Y, Z) for s in (1, -1))
BURN = 9.0                                                                     # metres the soot reaches from a break
wreck = empty("OathkeepersAnvilWreck", 5)
for i, (label, planes) in enumerate(PIECES):
    bm = bmesh.new()
    bm.from_mesh(base)
    for co, n in planes:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=-n, dist=1e-4, clear_outer=True)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    lo = [min(v.co[k] for v in bm.verts) for k in range(3)]
    hi = [max(v.co[k] for v in bm.verts) for k in range(3)]
    away = lambda p, planes=planes: min((p - co).dot(n) for co, n in planes)    # distance from the nearest break
    for _ in range(3):                                                         # skin fine enough there for the soot to fade
        big = [f for f in bm.faces if f.calc_area() > 4 and min(away(v.co) for v in f.verts) < BURN]
        tri = bmesh.ops.triangulate(bm, faces=big)["faces"] if big else []
        long_ = [e for e in {e for f in tri for e in f.edges} if e.calc_length() > 2.6]
        if long_:
            bmesh.ops.subdivide_edges(bm, edges=long_, cuts=1)
    soot = bm.verts.layers.float_color.new("Soot")
    for v in bm.verts:
        t = min(max(away(v.co) / BURN + .30 * noise.noise(v.co * .16) + .12 * noise.noise(v.co * .5), 0), 1)
        k = .08 + .92 * t * t * (3 - 2 * t)
        v[soot] = (k, k, k, 1)
    cells = 0
    for j, (co, n) in enumerate(planes):
        fr = frame(co, n, Z if abs(n.z) < .7 else Y)

        def within(u, v, fr=fr, j=j):
            p = fr @ Vector((u, v, .4))
            return all((p - c2).dot(n2) > 1.0 for k2, (c2, n2) in enumerate(planes) if k2 != j) and all(lo[k] < p[k] < hi[k] for k in range(3)) and all(solid_(fr @ Vector((u + du, v + dv, .4))) for du, dv in ((-1.1, 0), (1.1, 0), (0, 1.1), (0, -1.1)))
        cells += guts(bm, fr, (-61.6, 61.6), (-61.6, 61.6), within, 5.5, 2.8, .3)
    for v in bm.verts:                                                         # decks and pipes inside stay readable
        if v[soot][3] < .5:
            v[soot] = (.7, .7, .7, 1)
    mid = Vector([(lo[k] + hi[k]) / 2 for k in range(3)])
    bm.transform(Matrix.Translation(-mid))
    ob = finish(bm, f"Piece_{i + 1:02d}", wreck)
    ob.location = mid
    ob.data.color_attributes.active_color = ob.data.color_attributes["Soot"]
    pts = bmesh.new()                                                          # collision: the hull wrapped tight round the piece
    for v in list(ob.data.vertices)[::5]:
        pts.verts.new(v.co)
    hull = bmesh.ops.convex_hull(pts, input=pts.verts[:])
    bmesh.ops.delete(pts, geom=[g for g in {*hull["geom_interior"], *hull["geom_unused"]} if isinstance(g, bmesh.types.BMVert) and g.is_valid], context="VERTS")
    bmesh.ops.dissolve_limit(pts, angle_limit=math.radians(14), verts=pts.verts[:], edges=pts.edges[:])
    for f in pts.faces:
        f.material_index = HIDDEN
    c = finish(pts, f"Collision_Piece_{i + 1:02d}", ob)
    c.hide_render = True
    print("CHECK piece", i + 1, label, "structure cells", cells, "size", [round(hi[k] - lo[k]) for k in range(3)])
unwrap([o for o in wreck.children_recursive if o.type == "MESH" and not o.data.uv_layers])
redo_uv(wreck)
for o in [ship_root, *ship_root.children_recursive]:
    bpy.data.objects.remove(o)
for o in damaged.children:
    o.name = o.name.replace("_dmg", "").replace("Collision_Dmg_", "Collision_")
export(damaged, "damage/oathkeepers_anvil_damaged.glb", export_vertex_color="ACTIVE")
export(wreck, "damage/oathkeepers_anvil_wreck.glb", export_vertex_color="ACTIVE")
print("BUILD OK triangles: damaged", tri_count(damaged), "wreck", tri_count(wreck), "helpers", tri_count(damaged, True), tri_count(wreck, True))

# ---------------------------------------------------------------- pictures
show_vertex_colour(damaged, wreck)
starfield()
sun = suns()
cam = camera_and_look()
cam.data.clip_start = .5
fires = [lamp("Fire", "POINT", 9000, (1, .30, .06), fr @ Vector((0, 0, 1.6)), shadow_soft_size=1) for fr, a, b in WOUNDS]
DRIFT = [((0, -20, -5), (.18, .10, .22)), ((13, -4, 5), (.06, .24, -.12)), ((-14, -3, -4), (-.12, -.20, .10)), ((19, 15, -7), (.20, .16, -.26)), ((-17, 17, 5), (-.16, .22, .30)), ((2, 8, 20), (-.16, .20, .16))]
rest = [(o.location.copy(), o.rotation_euler.copy()) for o in wreck.children]
for name, top, loc, target, lens, key_dir in (("31_damaged", damaged, (150, -92, 58), (0, 1, 0), 42, (-.80, .30, -.52)), ("32_wreck", wreck, (176, -158, 92), (0, 2, 3), 40, (-.62, .66, -.42)),
                                              ("x_wound", damaged, (44, 8, 10), (17, 26, 4), 34, (-.80, .30, -.52)), ("x_break", wreck, (52, -62, 10), (8, -26, 0), 32, (-.75, .62, -.35))):
    if name not in ONLY if ONLY else name.startswith("x_"):
        continue
    for t in (damaged, wreck):
        for o in t.children_recursive:
            o.hide_render = is_helper(o) or t is not top
    for o, (p, q), (dp, dq) in zip([o for o in wreck.children], rest, DRIFT):
        o.location, o.rotation_euler = p + Vector(dp), dq
    for o in fires:
        o.hide_render = top is not damaged
    point_along(sun, key_dir)
    cam.data.lens = lens
    aim(cam, loc, target)
    shoot(OUT, name)
