"""Cuts battle damage into the finished Foregone Conclusion.

Run:  python ..\\tools\\run_blender.py build_damage.py   optional: --only 31_damaged (or none)  --out DIR  --draft
Method after oathkeepers-anvil/build_damage.py. Reads foregone_conclusion.glb. Writes damage/foregone_conclusion_damaged.glb
(same origin, scale and part names as the ship, no clips) and damage/foregone_conclusion_wreck.glb (Piece_01 to Piece_07,
each with its own pivot and collision, where they sat in the whole ship), and renders 31 and 32.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hull import *  # noqa: E402,F403
from mathutils import noise  # noqa: E402

ONLY, OUT = options(sys.argv)
os.makedirs(os.path.join(HERE, "damage"), exist_ok=True)
scene = start()
CHAR = len(MATS)
MATS.append(material("Charred metal", (.016, .014, .014), .1, .9))
LIT = {MATS[i].name for i in (WINDOW, GLOW, CORE, RED, GREEN)}
rnd = random.Random(12)
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "foregone_conclusion.glb"))
ship_root = next(o for o in scene.objects if o.parent is None)
for o in list(scene.objects):
    if o.animation_data:
        o.animation_data_clear()
bpy.context.view_layer.update()
LOOKUP = {m.name: i for i, m in enumerate(MATS)}
for m in bpy.data.materials:                                                   # materials the ship made for itself, such as its glass
    if m.name.split(".")[0] not in LOOKUP:
        LOOKUP[m.name.split(".")[0]] = len(MATS)
        MATS.append(m)
parts = [o for o in scene.objects if o.type == "MESH" and not is_helper(o) and not o.name.startswith(("BayField", "AirlockPlug"))]


def world_mesh(o, turn=None):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.transform((turn or Matrix()) @ o.matrix_world)
    names = [m.name.split(".")[0] for m in o.data.materials]
    for f in bm.faces:
        f.material_index = LOOKUP[names[f.material_index]]
    return bm


def guts(bm, fr, us, vs, inside, depth=5.5, cell=2.2, start_=0.0):
    """Decks, frames, pipes and a closing bulkhead behind a torn opening. fr looks into the ship along +Z."""
    nu, nv = int((us[1] - us[0]) / cell), int((vs[1] - vs[0]) / cell)
    ok = sorted((i, j) for i in range(nu) for j in range(nv) if inside(us[0] + (i + .5) * cell, vs[0] + (j + .5) * cell))
    box = lambda u0, u1, v0, v1, d0, d1, m: skin(bm, [[fr @ Vector(p) for p in ((u0, v0, d), (u1, v0, d), (u1, v1, d), (u0, v1, d))] for d in (d0, d1)], m)
    every = 2 if cell < 1.8 else 1
    for i, j in ok:
        u, v = us[0] + i * cell, vs[0] + j * cell
        box(u, u + cell, v, v + cell, start_ + depth, start_ + depth + .25, SOOT)
        if j % every == 0:                                                     # deck, bitten off at the torn edge
            box(u, u + cell, v, v + .22, start_ + rnd.uniform(-.1, .32 * depth), start_ + depth, SLATE)
        if i % 2 == 0:                                                         # bent frames, like the ones in every room
            box(u, u + .28, v, v + cell, start_ + rnd.uniform(.2, .5), start_ + rnd.uniform(.9, 1.4), STEEL)
        if rnd.random() < .6:                                                  # pipes and cable runs, snapped at different lengths
            a, b = u + rnd.uniform(.3, cell - .2), v + rnd.uniform(.4, cell - .2)
            rod(bm, fr @ Vector((a, b, start_ + rnd.uniform(-1.0, .25 * depth))), fr @ Vector((a + rnd.uniform(-.3, .3), b, start_ + depth)), rnd.uniform(.05, .16), rnd.choice((PALE, VIOLET, STEEL, SOOT)), 6)
        if rnd.random() < .12:                                                 # something is still live
            box(u + .3, u + cell - .3, v + .4, v + .7, start_ + depth - .3, start_ + depth - .1, CORE)
        elif rnd.random() < .3:
            box(u + .2, u + cell * .7, v + .25, v + cell * .65, start_ + depth * .7, start_ + depth, rnd.choice((INDIGO, SLATE, GRAPH)))
    return len(ok)


# ---------------------------------------------------------------- damaged ship
TURN = {}                                                                      # the port case has jumped its hinge; the port lance hangs
hinge = Vector((HINGE[0], 4, HINGE[1]))
jam = Matrix.Translation(hinge + Vector((.3, 0, .4))) @ Matrix.Rotation(math.radians(9), 4, "Y") @ Matrix.Rotation(math.radians(-1.6), 4, "Z") @ Matrix.Translation(-hinge)
lp = Vector((LANCE[0], -40.2, LANCE[1]))
droop = Matrix.Translation(lp + Vector((.2, -1.4, -.3))) @ Matrix.Rotation(math.radians(7), 4, "X") @ Matrix.Rotation(math.radians(5), 4, "Z") @ Matrix.Translation(-lp)
for o in parts:
    if o.name.startswith("CasePort") or (o.parent and o.parent.name.startswith("CasePort")):
        TURN[o] = jam
    if o.name.startswith("LancePort"):
        TURN[o] = droop
trees_now = [(o.name, BVHTree.FromPolygons([TURN.get(o, Matrix()) @ o.matrix_world @ v.co for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons])) for o in parts]


def breach(p_out, toward, a, b, deep):
    d = Vector(toward).normalized()
    c = Vector(p_out) + d * min(h[3] for _, t in trees_now if (h := t.ray_cast(Vector(p_out), d, 200))[0] is not None)
    return frame(c, d, Z if abs(d.z) < .8 else Y), a, b, deep


WOUNDS = [breach((52, -8, 40), (-.62, 0, -.78), 8.5, 6.5, 2.6), breach((40, 25, -6.3), (-1, .05, 0), 5.6, 2.7, 4.6), breach((22, -58, -1.0), (-.72, .69, .02), 3.4, 2.2, 3.6), breach((1.5, 26, 40), (0, 0, -1), 3.4, 5.4, 4.0)]
rims = [[(t, rnd.uniform(.72, 1.12)) for t in [2 * math.pi * (k + rnd.uniform(-.25, .25)) / 11 for k in range(11)]] for _ in WOUNDS]
INV = [w[0].inverted() for w in WOUNDS]
SPREAD = 2.3                                                                   # soot ends this many hole radii out


def inside_wound(i, p, grow=1.0):
    _, a, b, deep = WOUNDS[i]
    q = INV[i] @ p
    return -5 < q.z < deep and all((q.x / a) * math.cos(t) + (q.y / b) * math.sin(t) < r * grow for t, r in rims[i])


def soot_reach(i, p):
    _, a, b, _ = WOUNDS[i]
    q = INV[i] @ p
    return max(max((q.x / a) * math.cos(t) + (q.y / b) * math.sin(t) - r for t, r in rims[i]) + 1, 1 + max(0, abs(q.z) - 5) * .4)


def paint_soot(o):
    """Vertex colour that multiplies the paint: near black at a torn edge, streaked, gone at SPREAD."""
    dark = .62 if o.name.startswith("BreachStructure") else .07
    at = o.data.color_attributes.new("Soot", "FLOAT_COLOR", "POINT")
    for v, c in zip(o.data.vertices, at.data):
        p, keep = o.matrix_world @ v.co, 1.0
        for i, (_, a, b, _) in enumerate(WOUNDS):
            r = soot_reach(i, p)
            if r > SPREAD * 1.6:
                continue
            q = INV[i] @ p
            streak = .28 * noise.noise(Vector((math.atan2(q.y / b, q.x / a) * 3.2, i * 7.0, 0))) + .12 * noise.noise(p * .45)
            t = min(max((r - 1) / (SPREAD - 1) + streak * min(1, max(0, r - 1) * 3), 0), 1)
            keep = min(keep, dark + (1 - dark) * t * t * (3 - 2 * t))
        c.color = (keep, keep, keep, 1)
    o.data.color_attributes.active_color = at


damaged = empty("ForegoneConclusionDamaged", 5)
for o in parts:
    bm = world_mesh(o, TURN.get(o))
    for i, (fr, a, b, deep) in enumerate(WOUNDS):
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
            big = [f for f in bm.faces if f.calc_area() > 2.5 and any(soot_reach(i, v.co) < SPREAD for v in f.verts)]
            if not big:
                break
            tri = bmesh.ops.triangulate(bm, faces=big)["faces"]
            bmesh.ops.subdivide_edges(bm, edges=[e for e in {e for f in tri for e in f.edges} if e.calc_length() > 2.0], cuts=1)
    for f in bm.faces:                                                         # dark systems: port drive, three coils, most of the port side
        name = MATS[f.material_index].name
        if name in LIT:
            p = f.calc_center_median()
            if o.name.startswith(("DriveGlow_01", "FTLGlow_04", "FTLGlow_05", "FTLGlow_07")) or p.x > 3 or (o.name.startswith("DriveCradle") and 16 < p.y < 38) or rnd.random() < .15:
                f.material_index = SOOT
    if not bm.faces:
        bm.free()
        continue
    finish(bm, o.name + "_dmg", damaged)
bm = bmesh.new()
for i, (fr, a, b, deep) in enumerate(WOUNDS):
    n = guts(bm, fr, (-a * 1.25, a * 1.25), (-b * 1.25, b * 1.25), lambda u, v, i=i, fr=fr: inside_wound(i, fr @ Vector((u, v, 0)), 1.12), deep - .7, 1.2, .7)
    print("CHECK wound", i + 1, "at", [round(q, 1) for q in fr.translation], "structure cells", n)
    for k in range(9):                                                         # curled plate edges round the hole
        t, r = rims[i][k]
        p = Vector((math.cos(t) * a * r * .97, math.sin(t) * b * r * .97, 0))
        w = Vector((-math.sin(t) * a, math.cos(t) * b, 0)).normalized() * rnd.uniform(.4, .9)
        o_ = Vector((math.cos(t), math.sin(t), 0)) * -rnd.uniform(.3, .8)
        z_ = Vector((0, 0, -rnd.uniform(.4, 1.1)))
        skin(bm, [[fr @ q for q in (p - w, p + w, p + w + Vector((0, 0, .16)), p - w + Vector((0, 0, .16)))], [fr @ q for q in (p - w * .4 + o_ + z_, p + w * .5 + o_ + z_, p + w * .5 + o_ + z_ + Vector((0, 0, .1)), p - w * .4 + o_ + z_ + Vector((0, 0, .1)))]], CHAR)
finish(bm, "BreachStructure", damaged)
for o in [o for o in scene.objects if o.type == "MESH" and o.name.startswith("Collision_") and o.parent]:
    me = o.data.copy()
    me.transform(o.matrix_world)
    c = bpy.data.objects.new(o.name.replace("Collision_", "Collision_Dmg_"), me)
    scene.collection.objects.link(c)
    c.parent, c.hide_render = damaged, True
for i, (fr, *_ ) in enumerate(WOUNDS):
    empty(f"Breach_{i + 1:02d}", 2, damaged, fr.translation, (-(fr.to_3x3() @ Z)).to_track_quat("-Y", "Z").to_euler())
unwrap([o for o in damaged.children_recursive if o.type == "MESH" and not o.data.uv_layers])
for o in damaged.children_recursive:
    if o.type == "MESH" and not is_helper(o):
        paint_soot(o)

# ---------------------------------------------------------------- wreck: seven pieces
case_part = lambda s: lambda o: o.name.startswith("Case" + s) or bool(o.parent and o.parent.name.startswith("Case" + s))
lance_part = lambda o: o.name.startswith(("LancePort", "LanceHousingPort"))
rest_part = lambda o: not case_part("Port")(o) and not case_part("Stbd")(o) and not lance_part(o)
UC = .47                                                                       # where the starboard case snapped, as a share of its length
PROW, WAIST, SNAP = (Vector((0, -24.5, 0)), Vector((.13, 1, .18)).normalized()), (Vector((0, 16.4, 0)), Vector((-.10, 1, -.12)).normalized()), (Vector((0, CY0 + CYL * UC, 0)), Vector((0, 1, 0)))
flip = lambda c: (c[0], -c[1])
PIECES = [("prow", rest_part, [flip(PROW)]), ("middle", rest_part, [PROW, flip(WAIST)]), ("drive", rest_part, [WAIST]), ("port case", case_part("Port"), []),
          ("starboard case, fore", case_part("Stbd"), [flip(SNAP)]), ("starboard case, aft", case_part("Stbd"), [SNAP]), ("port lance", lance_part, [])]
BURN = 8.0


def in_hull(p):
    hw, z0, z1 = keel(p.y)
    return (abs(p.x) < hw - .9 and z0 + .9 < p.z < z1 - 1.0 - max(0, abs(p.x) - (hw - CUTT))) or (p.y < 0 and math.hypot(p.x + LANCE[0], p.z - LANCE[1]) < 1.7)


wreck = empty("ForegoneConclusionWreck", 5)
for i, (label, belongs, planes) in enumerate(PIECES):
    bm = bmesh.new()
    for o in parts:
        if belongs(o):
            tmp = world_mesh(o)
            me = bpy.data.meshes.new("t")
            tmp.to_mesh(me)
            tmp.free()
            bm.from_mesh(me)
            bpy.data.meshes.remove(me)
    for f in bm.faces:
        if MATS[f.material_index].name in LIT and rnd.random() < .93:
            f.material_index = SOOT
    for co, n in planes:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=-n, dist=1e-4, clear_outer=True)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    if label == "port case":
        away = lambda p: (p - hinge).length - 5
    elif label == "port lance":
        away = lambda p: min((p - Vector((12.5, y, -5.2))).length - 1.5 for y in (-18.5, -30.5))
    else:
        away = lambda p, planes=planes: min((p - co).dot(n) for co, n in planes)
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
    if "case" in label:                                                        # broken shell: a honeycomb core between the two skins
        s = 1 if "port" in label else -1
        if planes:
            sg = 1 if planes[0][1].y > 0 else -1
            for v0, v1, *_, lift in STRIPS:
                n_ = max(6, int((v1 - v0) * 60))
                for j in range(n_):
                    va, vb = v0 + (v1 - v0) * (j + .06) / n_, v0 + (v1 - v0) * (j + .94) / n_
                    du = sg * rnd.uniform(-.012, .004)
                    skin(bm, [[case(s, UC + q, a, lift + h) for a, h in ((va, -.82), (vb, -.82), (vb, -.08), (va, -.08))] for q in (du, sg * .03)], (SOOT, STEEL, SLATE)[j % 3])
                    cells += 1
        for u in (.20, .37, .54):                                              # the arms that held it, torn off short
            if not planes or (u - UC) * planes[0][1].y > 0:
                q = case(s, u, .80, -1.0)
                for d in (-1, 1):
                    rod(bm, q + Vector((0, d * .8, 0)), q + Vector((-s * rnd.uniform(1.2, 3), d * 1.4, -rnd.uniform(.4, 1.2))), .28, STEEL, 8)
                    rod(bm, q + Vector((0, d * .3, 0)), q + Vector((-s * rnd.uniform(.8, 2.4), d * .2, rnd.uniform(-1, .4))), .10, PALE, 6)
    elif label == "port lance":
        for y in (-18.5, -30.5):
            for d in range(7):
                p = Vector((12.6, y + rnd.uniform(-1.3, 1.9), LANCE[1] + rnd.uniform(-.7, .7)))
                rod(bm, p + X * 1.2, p - X * rnd.uniform(.2, 1.6), rnd.uniform(.05, .16), rnd.choice((PALE, VIOLET, STEEL)), 6)
    else:
        for co, n in planes:
            fr = frame(co, n, Z)
            cells += guts(bm, fr, (-19.8, 19.8), (-14.3, 14.3), lambda u, v, fr=fr: all(in_hull(fr @ Vector((u + a, v + b, .4))) for a, b in ((0, 0), (-.8, 0), (.8, 0), (0, .8), (0, -.8))), 5.0, 2.2, .2)
    for v in bm.verts:                                                         # decks and pipes inside stay readable
        if v[soot][3] < .5:
            v[soot] = (.7, .7, .7, 1)
    lo = [min(v.co[k] for v in bm.verts) for k in range(3)]
    hi = [max(v.co[k] for v in bm.verts) for k in range(3)]
    mid = Vector([(lo[k] + hi[k]) / 2 for k in range(3)])
    bm.transform(Matrix.Translation(-mid))
    ob = finish(bm, f"Piece_{i + 1:02d}", wreck)
    ob.location = mid
    ob.data.color_attributes.active_color = ob.data.color_attributes["Soot"]
    pts = bmesh.new()                                                          # collision: the hull wrapped tight round the piece
    for v in list(ob.data.vertices)[::5]:
        pts.verts.new(v.co)
    hull_ = bmesh.ops.convex_hull(pts, input=pts.verts[:])
    bmesh.ops.delete(pts, geom=[g for g in {*hull_["geom_interior"], *hull_["geom_unused"]} if isinstance(g, bmesh.types.BMVert) and g.is_valid], context="VERTS")
    bmesh.ops.dissolve_limit(pts, angle_limit=math.radians(14), verts=pts.verts[:], edges=pts.edges[:])
    for f in pts.faces:
        f.material_index = HIDDEN
    c = finish(pts, f"Collision_Piece_{i + 1:02d}", ob)
    c.hide_render = True
    print("CHECK piece", i + 1, label, "structure cells", cells, "size", [round(hi[k] - lo[k]) for k in range(3)])
unwrap([o for o in wreck.children_recursive if o.type == "MESH" and not o.data.uv_layers])
print("CHECK meshes without UVs:", [o.name for t in (damaged, wreck) for o in t.children_recursive if o.type == "MESH" and not o.data.uv_layers] or "none")
for o in [ship_root, *ship_root.children_recursive]:
    bpy.data.objects.remove(o)
for o in damaged.children:
    o.name = o.name.replace("_dmg", "").replace("Collision_Dmg_", "Collision_")
export(damaged, "damage/foregone_conclusion_damaged.glb", export_vertex_color="ACTIVE")
export(wreck, "damage/foregone_conclusion_wreck.glb", export_vertex_color="ACTIVE")
print("DAMAGE TRIS damaged", tri_count(damaged), "wreck", tri_count(wreck), "helpers", tri_count(damaged, True), tri_count(wreck, True))

# ---------------------------------------------------------------- pictures
show_vertex_colour(damaged, wreck)
starfield()
sun = suns()
cam = camera_and_look()
cam.data.clip_start = .5
fires = [lamp("Fire", "POINT", 5000, (1, .42, .12), w[0] @ Vector((0, 0, 1.2)), shadow_soft_size=1) for w in WOUNDS]
DRIFT = [((-4, -20, -6), (.16, .10, .20)), ((0, 0, -4), (.05, .16, -.08)), ((6, 20, -8), (-.14, .12, -.24)), ((24, 4, 18), (.10, .75, .16)), ((-16, -12, 14), (-.20, -.5, .22)), ((-20, 18, 6), (.24, -.35, -.20)), ((16, -22, -10), (.2, .3, .5))]
rest = [(o.location.copy(), o.rotation_euler.copy()) for o in wreck.children]
for name, top, loc, target, lens, key_dir in (("31_damaged", damaged, (112, -112, 46), (3, -1, -1), 50, (-.80, .30, -.52)), ("32_wreck", wreck, (150, -150, 78), (4, -2, -5), 37, (-.62, .60, -.50)),
                                              ("x_wound", damaged, (38, 8, 0), (13, 22, -5), 34, (-.80, .30, -.42)), ("x_break", wreck, (40, -66, 12), (2, -34, -4), 32, (-.70, .68, -.35)), ("x_seam", damaged, (22, 52, 34), (1, 25, 6), 40, (-.6, -.5, -.6)), ("x_wreck2", wreck, (-120, 130, 60), (0, 2, 1), 42, (.62, -.60, -.50))):
    if (name not in ONLY) if ONLY else (name.startswith("x_") and "--draft" not in sys.argv):
        continue
    for t in (damaged, wreck):
        for o in t.children_recursive:
            o.hide_render = is_helper(o) or t is not top
    for o, (p, q), (dp, dq) in zip(list(wreck.children), rest, DRIFT):
        o.location, o.rotation_euler = p + Vector(dp), dq
    for o in fires:
        o.hide_render = top is not damaged
    point_along(sun, key_dir)
    cam.data.lens = lens
    aim(cam, loc, target)
    shoot(OUT, name)
