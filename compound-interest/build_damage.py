"""Builds the damaged and wrecked states of Compound Interest from the finished ship file.

Run through the fleet queue:  run_blender.py build_damage.py [--draft] [--only 31_damaged,32_wreck]
Writes damage/compound_interest_damaged.glb and damage/compound_interest_wreck.glb (Piece_01 to Piece_07).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_ship import *  # noqa: E402,F403
from build_ship import MATS  # noqa: E402
from mathutils import noise  # noqa: E402

SOOT = 10                                            # added material: scorched armor
SKIP = ("Collision_", "Trigger_", "BayField", "Icosphere", "AirlockBlank")
DEAD = {LIGHT: SHADE, GOLD: BRASS, RED: SHADE, GREEN: SHADE}
rnd = random.Random(23)


def begin():
    scene = setup(23)
    MATS.append(material("Scorched armor", (.016, .013, .013), .1, .88))
    return scene


def load(path="compound_interest.glb"):
    """Every visible part of the ship as (name, mesh in ship space with this file's material numbers)."""
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, path))
    order = [m.name for m in MATS]
    out, junk = [], list(bpy.context.selected_objects)
    for ob in junk:
        if ob.animation_data:
            for tr in ob.animation_data.nla_tracks:
                tr.mute = True
    bpy.context.view_layer.update()
    for ob in junk:
        if ob.type != "MESH" or ob.name.startswith(SKIP):
            continue
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.transform(ob.matrix_world)
        names = [m.name.rsplit(".", 1)[0] if m.name[-4:-3] == "." else m.name for m in ob.data.materials]
        for f in bm.faces:
            f.material_index = order.index(names[f.material_index])
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        out.append((ob.name.split(".")[0], bm))
    for ob in junk:
        bpy.data.objects.remove(ob)
    return out


def ragged(center, axis, r, n=11, seed=0):
    """Planes of an irregular torn hole: a many-sided plug along axis. Returned as (point, outward normal)."""
    q = random.Random(seed)
    axis = Vector(axis).normalized()
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    planes = []
    for i in range(n):
        a = 2 * math.pi * (i + q.uniform(-.3, .3)) / n
        d = u * math.cos(a) + v * math.sin(a)
        planes.append((Vector(center) + d * r * q.uniform(.72, 1.06), (d + axis * q.uniform(-.25, .25)).normalized()))
    return planes + [(Vector(center) - axis * r * 1.4, -axis), (Vector(center) + axis * r * 1.6, axis)]


def carve(bm, planes, center, reach, keep=None):
    """Cuts every face along the plug and deletes (or recolors, with keep) what falls inside it."""
    for p, n in planes:
        near = [f for f in bm.faces if (f.calc_center_median() - center).length < reach + math.sqrt(f.calc_area())]
        if not near:
            return 0
        geom = {*near, *(e for f in near for e in f.edges), *(v for f in near for v in f.verts)}
        bmesh.ops.bisect_plane(bm, geom=list(geom), dist=1e-4, plane_co=p, plane_no=n)
    inside = [f for f in bm.faces if all((f.calc_center_median() - p).dot(n) < 0 for p, n in planes)]
    if keep is None:
        bmesh.ops.delete(bm, geom=inside, context="FACES")
    else:
        for f in inside:
            f.material_index = keep if f.material_index not in (GLASS,) else SHADE
    return len(inside)


def rubble(bm, M, w, h, depth, sparks=3, deck=3.0):
    """What a breach shows: decks, frames, torn beams, ducts and broken rooms behind local y = 0."""
    n = max(int(h / deck), 1)
    prism(bm, M, chamfered(w * .98, h * .5, min(w, h) * .2), -depth - .3, -depth, SHADE)
    for i in range(n + 1):
        z = -h / 2 + h * i / n
        k = 1 - .55 * abs(2 * i / n - 1) ** 2
        for j in range(5):                           # deck plates, each torn off at its own length
            x0, x1 = (-1 + .4 * j) * w * k, (-.6 + .4 * j) * w * k
            box(bm, M, ((x0 + x1) / 2, -depth / 2 - .2 - rnd.uniform(0, .25) * depth, z), (x1 - x0 - .04, depth * rnd.uniform(.55, .95), .22), CREAM if (i + j) % 3 else STEEL)
        beam(bm, M, (-w * k, -1.0, z - .25), (w * k, -1.0 - rnd.random(), z - .25), .26, BRASS if i % 2 else STEEL)
        if i < n:
            for j in range(4):                       # partitions of ruined rooms
                x = rnd.uniform(-.8, .8) * w * k
                box(bm, M, (x, -depth * .62, z + deck * .42), (.10, depth * rnd.uniform(.4, .75), deck * rnd.uniform(.5, .85)), CREAM if j % 2 else SOOT)
            for j in range(2):
                y = -depth * rnd.uniform(.3, .8)
                beam(bm, M, (-w * k * rnd.uniform(.5, .95), y, z + deck * .78), (w * k * rnd.uniform(.4, .95), y, z + deck * .74), rnd.choice((.16, .28)), BRASS if j else STEEL)
    for i in range(max(int(w / 1.3), 3)):            # vertical frames, some snapped and bent outward
        x = -w * .9 + 1.8 * w * i / max(int(w / 1.3) - 1, 2)
        z1 = h / 2 * (1 - .6 * abs(x / w))
        beam(bm, M, (x, -.75, -z1), (x, -.75, z1 * rnd.uniform(-.1, .9)), .24, STEEL)
        if i % 2:
            z = rnd.uniform(-.4, .4) * z1
            beam(bm, M, (x, -.9, z), (x + rnd.uniform(-.8, .8), rnd.uniform(.3, 1.3), z + rnd.uniform(-.6, .9)), .22, SOOT, .08)
    for _ in range(sparks):
        box(bm, M, (rnd.uniform(-.7, .7) * w, -depth * rnd.uniform(.5, .9), rnd.uniform(-.35, .35) * h), (.5, .12, .14), GOLD)


def trim(bm, inward, gap=.3):
    """Cuts breach structure back to the line of the lost armor: whatever stands outside the hull is drawn in along inward."""
    d = Vector(inward).normalized()

    def out(p):
        ring = plan(min(max(p.z, -19), 46.9), -gap)
        return max((p - a).dot(Vector((b.y - a.y, a.x - b.x, 0)).normalized()) for a, b in zip(ring, ring[1:] + ring[:1]))
    lost = set()
    for v in bm.verts:
        if out(v.co) <= 0:
            continue
        lo, hi = 0.0, 14.0
        if out(v.co + d * hi) > 0:
            lost.add(v)
            continue
        for _ in range(14):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if out(v.co + d * mid) > 0 else (lo, mid)
        v.co += d * hi
    bmesh.ops.delete(bm, geom=list(lost), context="VERTS")
    flat = [f for f in bm.faces if f.calc_area() < 1e-4]
    bmesh.ops.delete(bm, geom=flat, context="FACES")


def join(bm, other):
    """Adds a finished bmesh to another."""
    me = bpy.data.meshes.new("part")
    other.to_mesh(me)
    other.free()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)


def frame_at(p, n):
    """Local frame at a surface point: y outward along n, z as close to up as it can be."""
    n = Vector(n).normalized()
    up = Vector((0, 0, 1)) if abs(n.z) < .85 else Vector((0, -1, 0))
    x = n.cross(up).normalized()
    return frame_of(x, n, x.cross(n).normalized(), Vector(p))


def grid(bm, c, n, r):
    """Splits the large plates round a hit, so the soot painted on their corners can fade evenly."""
    n = Vector(n).normalized()
    u = n.orthogonal().normalized()
    for d in (u, n.cross(u)):
        for t in (-2.4, -2.0, -1.65, -1.3, -1.0, -.6, 0, .6, 1.0, 1.3, 1.65, 2.0, 2.4):
            near = [f for f in bm.faces if max(abs((v.co - c).dot(d)) for v in f.verts) > .25 and min((v.co - c).length for v in f.verts) < r * 2.5
                    and max((v.co - f.verts[0].co).length for v in f.verts) > r * .22]
            geom = {*near, *(e for f in near for e in f.edges), *(v for f in near for v in f.verts)}
            if geom:
                bmesh.ops.bisect_plane(bm, geom=list(geom), dist=1e-4, plane_co=c + d * t * r, plane_no=d)


def fade(d):
    """Soot from 0 (at the hole) to 1 (clean), as a brightness."""
    d = min(max(d, 0), 1)
    return .05 + .95 * d * d * (3 - 2 * d)


def burnt(hits):
    """Brightness near a list of (center, direction, radius): dark at the rim, clean at a little over 2 radii."""
    def at(p):
        w = .16 * noise.noise(p * .22)
        return min((fade(((p - c).length / r - .95) / 1.35 + w) for c, _, r in hits), default=1)
    return at


def paint(ob, at=None):
    """Writes soot as vertex colors, which glTF multiplies with the material color."""
    me = ob.data
    me.shade_flat()                                  # every panel here is flat, and flat shading hides the extra cuts
    layer = me.color_attributes.new("Soot", "FLOAT_COLOR", "POINT")
    for v, c in zip(me.vertices, layer.data):
        k = at(ob.matrix_world @ v.co) if at else 1
        c.color = (k, k, k, 1)
    me.color_attributes.active_color = layer
    me.color_attributes.render_color_index = 0


def show_soot():
    """Makes the materials of this scene multiply by the painted soot; call it after the export."""
    for m in MATS:
        nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
        mix, col = nt.nodes.new("ShaderNodeMix"), nt.nodes.new("ShaderNodeVertexColor")
        mix.data_type, mix.blend_type, col.layer_name = "RGBA", "MULTIPLY", "Soot"
        mix.inputs[0].default_value = 1
        mix.inputs[6].default_value = b.inputs["Base Color"].default_value
        nt.links.new(col.outputs["Color"], mix.inputs[7])
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])


def slim(bm):
    """Merges the slivers that cutting leaves behind, without touching shape or color borders."""
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1), use_dissolve_boundaries=False, verts=bm.verts, edges=bm.edges, delimit={"MATERIAL"})


def out_of(k, u, z):
    M = spot(k, u, z)
    return M.translation.copy(), M.to_3x3() @ Vector((0, 1, 0))


# ================================================================ damaged but flying
def damaged(parts):
    root = empty("CompoundInterest_Damaged", None, 20)
    hits = []                                        # center, outward direction, radius, structure width, height, depth
    for (c, n), r in ((out_of(1, .60, 21.0), 6.6), (out_of(1, .22, 33.5), 6.2), (out_of(2, .30, 1.0), 5.2), (out_of(7, .72, 33.0), 4.4), (out_of(3, .4, 30), 3.6), (out_of(0, .5, 12.0), 3.2), (out_of(6, .3, 3.5), 3.4), (out_of(1, .5, 41.5), 3.6)):
        hits.append((c, n, r))
    stub = Vector((-37, 0, 16.6))                    # the starboard upper pier has lost its head
    coil = [(Vector((26, -14, 3)), 0, 5.0), (Vector((14, -27, -9)), 0, 3.4)]
    clean = burnt(hits + coil + [(stub, 0, 2.6)])
    dark_coils = ("FTL_Glow_1", "FTL_Glow_2", "FTL_Glow_7")
    objs = []
    for name, bm in parts:
        light = name.startswith(("RecessedWindows", "TradingHallFrame", "ExternalGear"))
        if name.startswith("CargoBarge_StbdUpper") or name == "HallShutter_Stbd_3":
            bm.free()
            continue
        for i, (c, n, r) in enumerate(hits):
            if name in ("LaunchBay", "EngineBlock") or name.startswith(("Vault", "MainEngine", "Drive")):
                continue
            grow = {"CoreHull": .82, "ArmorPlating": 1.0, "RecessedWindows": 1.0}.get(name, .95)
            carve(bm, ragged(c, n, r * grow, 11, i + (0 if name == "CoreHull" else 40)), c, r * 1.3)
        if name == "FTLCage" or name.startswith("FTL_Glow"):       # one drive coil torn open, its ring bent round the gap
            for c, r, k in ((Vector((26, -14, 3)), 7.5, 301), (Vector((14, -27, -9)), 4.5, 302)):
                carve(bm, ragged(c, (c.x, c.y, 0), r * .8, 10, k + 9), c, r * 1.3)
        if name.startswith(("DockingPier_StbdUpper", "ManeuveringThrusters")):
            for f in range(3):                       # torn end: slanted bites instead of one clean cut
                off = Vector((0, (-3, 0, 3)[f], 0))
                cut = [(stub + off + Vector(((1.6, -.6, .9)[f], 0, 0)), Vector((1, (.35, 0, -.4)[f], (.3, -.25, .2)[f])).normalized()), (stub + off + Vector((0, 1.5, 0)), Vector((0, 1, 0))), (stub + off - Vector((0, 1.5, 0)), Vector((0, -1, 0)))]
                if f == 0:
                    cut[2] = (stub - Vector((0, 9, 0)), Vector((0, -1, 0)))
                if f == 2:
                    cut[1] = (stub + Vector((0, 9, 0)), Vector((0, 1, 0)))
                cut += [(stub + Vector((0, 0, 9)), Vector((0, 0, 1))), (stub - Vector((0, 0, 9)), Vector((0, 0, -1)))]
                carve(bm, cut, stub - Vector((7, 0, 0)), 22)
        for f in bm.faces:
            m, p = f.material_index, f.calc_center_median()
            if light and m == LIGHT and (noise.noise(p * .06 + Vector((3, 1, 7))) > -.08 or any((p - c).length < r * 2.6 for c, _, r in hits)):
                f.material_index = SHADE             # whole districts of the ship have lost power
            elif name in dark_coils or name.startswith(("DriveGlow_1", "DriveGlow_4", "DriveGlow_6")):
                f.material_index = DEAD.get(m, m)
        slim(bm)
        if not name.startswith(("RecessedWindows", "ExternalGear", "LaunchBay")):
            for c, n, r in hits:
                grid(bm, c, n, r)
        if len(bm.faces):
            objs.append(finish(bm, name, root))
            paint(objs[-1], clean)
        else:
            bm.free()
    bm = bmesh.new()
    for c, n, r in hits:
        flat = Vector((n.x, n.y, 0)) if abs(n.z) < .9 else n
        part = bmesh.new()
        rubble(part, frame_at(c - n.normalized() * .5, flat), r * 1.15, r * 2.3, min(r, 3.8), 3)
        trim(part, -flat)
        join(bm, part)
    rubble(bm, frame_at(stub + Vector((.3, 0, 0)), (-1, 0, 0)), 2.6, 5.0, 3.2, 2, 2.4)
    for i in range(7):
        beam(bm, I, (-34.5, rnd.uniform(-2.4, 2.4), 16.6 + rnd.uniform(-2, 2)), (-39 - rnd.random() * 2, rnd.uniform(-3, 3), 16.6 + rnd.uniform(-3, 3)), .3, SOOT, .1)
    objs.append(finish(bm, "BreachStructure", root))
    paint(objs[-1])
    bm = bmesh.new()                                 # emergency lighting strips stay on beside each breach
    for c, n, r in hits:
        M = frame_at(c, n)
        for s in (-1, 1):
            box(bm, M, (s * r * 1.25, .35, 0), (.2, .14, 1.8), RED)
    objs.append(finish(bm, "EmergencyLamps", root))
    paint(objs[-1])
    for i, (c, n, r) in enumerate(hits):
        empty(f"Vent_{i + 1:02d}", root, 4, c, forward=n)       # where an engine can place venting gas, sparks and fire
    helpers(root)
    return root


def helpers(root):
    """Simple convex collision shared by the intact form: lower body, hall, vaults, drive."""
    f = lambda zs: [p for z in zs for p in plan(z)]
    for name, pts in (("LowerHull", f((-19, -15, 5, 13.6))), ("Shoulder", f((13.6, 19, 26.4))), ("Hall", f((26.4, 37.4, 42.4))), ("Roof", f((42.4, 46.9)) + octa(9, 46.9, 9, 52)),
                      ("Vaults", octa(17.8, -19, 10.4, -46.6)), ("Drive", corners(-12.3, 12.3, 20, 60, -12.3, 12.3)), ("Yoke", octa(30.5, -19.4, 30.5, 14.4)),
                      ("PierPortUpper", corners(18, 50, -4.3, 4.3, 17, 24.4)), ("PierPortLower", corners(19, 50, -4.3, 4.3, -13, -6)), ("PierStbdUpper", corners(-38, -18, -4.3, 4.3, 12.6, 20)), ("PierStbdLower", corners(-50, -19, -4.3, 4.3, -6.6, .4))):
        hull(f"Collision_{name}", root, pts)


# ================================================================ broken apart
CUTS = {                                             # planes between pieces: point, normal
    "hall": (Vector((0, -13, 24)), Vector((0, -1, .12)).normalized()), "deck": (Vector((0, 0, 14.6)), Vector((.05, .06, 1)).normalized()),
    "stern": (Vector((0, 24.5, 0)), Vector((0, 1, .08)).normalized()), "keel": (Vector((0, 0, -19.6)), Vector((0, 0, -1))),
    "port": (Vector((24, 0, 0)), Vector((1, .1, 0)).normalized()), "stbd": (Vector((-24, 0, 0)), Vector((-1, .08, .05)).normalized())}
# piece: tests it must pass, drift, tumble in degrees
PIECES = [("ProwHall", [("deck", 1), ("hall", 1)], (6, -44, 30), (14, 8, -9)), ("CrownAndRoof", [("deck", 1), ("hall", -1)], (-8, 6, 34), (-9, 12, 14)),
          ("Core", [("deck", -1), ("stern", -1), ("keel", -1)], (0, 0, 0), (4, -5, 0)), ("DriveSection", [("deck", -1), ("stern", 1), ("keel", -1)], (14, 44, -10), (-16, 6, -20)),
          ("VaultStack", [("keel", 1)], (-6, 8, -34), (12, 17, 8)), ("PortPiers", [], (36, -8, 4), (8, -24, 14)), ("StarboardPiers", [], (-40, 4, 2), (-12, 21, -12))]


def side_of(p, key, jag):
    c, n = CUTS[key]
    return 1 if (p - c).dot(n) + jag * 2.6 * noise.noise(p * .31) + jag * noise.noise(p * .9 + Vector((5, 5, 5))) > 0 else -1


def shatter(bm, key):
    """Splits faces near a break into shards, so the break can run between them unevenly."""
    c, n = CUTS[key]
    near = [f for f in bm.faces if min(abs((v.co - c).dot(n)) for v in f.verts) < 3.2 or min((v.co - c).dot(n) for v in f.verts) < 0 < max((v.co - c).dot(n) for v in f.verts)]
    if not near:
        return
    u = n.orthogonal().normalized()
    v = n.cross(u)
    span = [(f.calc_center_median() - c) for f in near]
    lo, hi = min(min(s.dot(u), s.dot(v)) for s in span) - 3, max(max(s.dot(u), s.dot(v)) for s in span) + 3
    planes = [(c + n * d, (n + u * t).normalized()) for d, t in ((-1.7, .07), (0, -.05), (1.7, .04))]
    q = lo
    i = 0
    while q < hi:
        planes += [(c + u * q, (u + n * (.5 if i % 2 else -.45)).normalized()), (c + v * q, (v + n * (-.5 if i % 2 else .4)).normalized())]
        q += 5.2
        i += 1
    for p, m in planes:
        near = [f for f in bm.faces if f.is_valid and abs((f.calc_center_median() - c).dot(n)) < 3 + math.sqrt(f.calc_area()) and f.calc_area() > .5]
        geom = {*near, *(e for f in near for e in f.edges), *(w for f in near for w in f.verts)}
        if geom:
            bmesh.ops.bisect_plane(bm, geom=list(geom), dist=1e-4, plane_co=p, plane_no=m)


def wreck(parts):
    root = empty("CompoundInterest_Wreck", None, 20)
    bins = [bmesh.new() for _ in PIECES]
    for name, bm in parts:
        fixed = None
        if name.startswith(("DockingPier_Port", "CargoBarge_Port")):
            fixed = 5
        elif name.startswith(("DockingPier_Stbd", "CargoBarge_Stbd")):
            fixed = 6
        elif name.startswith(("Vault", "Nadir")):
            fixed = 4
        elif name.startswith(("MainEngine", "DriveGlow")):
            fixed = 3
        elif name.startswith(("FTL", "BeamTurret_5", "BeamTurret_6", "BeamTurret_7", "BeamTurret_8", "BayDoor", "LaunchBay")):
            fixed = 2
        elif name.startswith(("HallShutter", "ShutterBrow")):
            if name.endswith(("_2", "_3")):
                continue
        if name == "FTLCage" or name.startswith("FTL_Glow"):
            for p, n, c, r in ((Vector((27, 0, 0)), Vector((1, 0, 0)), Vector((27, -14, -4)), 9), (Vector((-27, 0, 0)), Vector((-1, 0, 0)), Vector((-20, 21, 0)), 8)):
                carve(bm, ragged(c, n if c.x > 0 else (-1, 1, 0), r, 9, int(c.x) + 70), c, r * 1.5)
        if name.startswith(("EngineBlock", "DockingPier")):         # cooling bands and end caps would close the broken ends like lids
            axis = 1 if name == "EngineBlock" else 0
            lids = [f for f in bm.faces if abs(f.normal[axis]) > .95 and f.calc_area() > 8 and abs(f.calc_center_median()[axis]) < (36 if axis else 29)]
            bmesh.ops.delete(bm, geom=lids, context="FACES_ONLY")
        if fixed is None and name.startswith(("CoreHull", "ArmorPlating", "RecessedWindows", "ExternalGear", "TradingHall", "HallShutter", "ShutterBrow", "EngineBlock", "ManeuveringThrusters")):
            for key in ("hall", "deck", "stern"):
                if not (name == "EngineBlock" and key == "hall"):
                    shatter(bm, key)
        jag = {"CoreHull": .5, "ArmorPlating": 1.0, "EngineBlock": .5}.get(name, .8)
        where = {}
        for f in bm.faces:
            p = f.calc_center_median()
            if f.material_index in (GLASS,) and noise.noise(p * .2) > -.5:
                continue
            if fixed is not None:
                k = fixed
            elif name == "ExternalGear" and 23 < math.hypot(p.x, p.y) < 34 and -21 < p.z < 16:
                k = 2                                # turret rings, launchers and shield nodes stay with the cage
            elif name == "ManeuveringThrusters" and abs(p.x) > 24:
                k = 5 if p.x > 0 else 6
            else:
                k = next((i for i, (_, tests, *_) in enumerate(PIECES[:5]) if all(side_of(p, key, jag if key != "keel" else 0) == s for key, s in tests)), 2)
            near = min(abs((p - CUTS[key][0]).dot(CUTS[key][1])) for key in ("hall", "deck", "stern")) if fixed is None else 9
            if name == "ArmorPlating" and near < 4 and noise.noise(p * .4) > .12:
                continue                             # plates blown off beside the breaks
            m = DEAD.get(f.material_index, f.material_index)
            where.setdefault(k, []).append((f, m))
        for k, items in where.items():
            made = {}
            for f, m in items:
                vs = []
                for v in f.verts:
                    if v not in made:
                        made[v] = bins[k].verts.new(v.co)
                    vs.append(made[v])
                try:
                    bins[k].faces.new(vs).material_index = m
                except ValueError:
                    pass
        bm.free()
    # what the breaks reveal: decks, frames and rooms, drawn on both sides of each one
    def deckplan(bm, z, up):
        """Horizontal break: floor of the open deck with broken walls standing on it."""
        s = 1 if up else -1
        a = plan(z, -.5)
        for t, m in ((0, STEEL), (-s * .5, SHADE)):
            bm.faces.new([bm.verts.new(p + Vector((0, 0, t))) for p in a]).material_index = m
        cx, cy = 17, 21
        for i in range(-5, 6):
            for j in range(-6, 7):
                x, y = i * 3.1, j * 3.4
                if not all((Vector((x, y, 0)) - Vector((p.x, p.y, 0))).dot(Vector((-(q.y - p.y), q.x - p.x, 0))) > 25 for p, q in zip(a, a[1:] + a[:1])):
                    continue
                h = .35 + 5.2 * abs(noise.noise(Vector((x * .13, y * .13, z))))
                x, y = x + rnd.uniform(-.7, .7), y + rnd.uniform(-.7, .7)
                if rnd.random() < .30:
                    continue
                if (i + j) % 2:
                    box(bm, I, (x, y, z + s * h / 2), (rnd.uniform(1.4, 3.4), .14, h), CREAM if rnd.random() < .5 else SOOT)
                else:
                    box(bm, I, (x, y, z + s * h / 2), (.14, rnd.uniform(1.6, 3.8), h * .8), CREAM if rnd.random() < .5 else SHADE)
                if rnd.random() < .45:
                    beam(bm, I, (x + 1, y + 1, z), (x + 1 + rnd.uniform(-1, 1), y + 1 + rnd.uniform(-1, 1), z + s * rnd.uniform(2, 4.2)), .30, STEEL if rnd.random() < .5 else BRASS, .12)
        for r in (6.5,):                             # the central cargo shaft
            lathe(bm, [(r, z + s * .1), (r, z + s * 2.4), (r - .3, z + s * 2.4), (r - .3, z + s * .1)], BRASS, 8, closed=True)

    def section(bm, y, d, z0, z1, width):
        """Vertical break across y: decks every three metres, frames, ducts, dark rooms further in."""
        M = T(0, y, (z0 + z1) / 2) @ (I if d > 0 else R(180, "Z"))
        rubble(bm, M, width, z1 - z0, 4.5, 0)
        for s in (-1, 1):
            for i in range(5):
                x = s * width * (.2 + .17 * i)
                beam(bm, M, (x, -2.5, rnd.uniform(-.4, .4) * (z1 - z0)), (x + rnd.uniform(-1.5, 1.5), rnd.uniform(.8, 3.4), rnd.uniform(-.42, .42) * (z1 - z0)), .32, SOOT, .1)

    def conduits(bm, M, w, h, n):
        """Broken pipes and hanging cables across a break, standing out from it by different lengths."""
        for i in range(n):
            x, z, r = rnd.uniform(-w, w), rnd.uniform(-h / 2, h / 2), rnd.choice((.14, .22, .34))
            reach = rnd.uniform(.2, 1.7)
            lathe(bm, [(r * .8, reach), (r, reach), (r, -3.4), (r * .8, -3.4)], (BRASS, CREAM, STEEL)[i % 3], 8, M @ T(x, 0, z) @ R(-90, "X"), closed=True)
            p = Vector((x + .5, -.6, z))
            for _ in range(3):
                q = p + Vector((rnd.uniform(-.35, .35), rnd.uniform(.25, .7), -rnd.uniform(.2, .7)))
                beam(bm, M, p, q, .07, SOOT)
                p = q

    deckplan(bins[2], 13.6, True)
    deckplan(bins[1], 16.4, False)
    section(bins[0], -15.6, 1, 17.5, 41.5, 17.5)
    section(bins[1], -11.0, -1, 17.0, 41.5, 17.0)
    section(bins[2], 20.2, 1, -8.4, 8.4, 8.6)
    section(bins[3], 25.6, -1, -7.8, 7.8, 7.2)
    conduits(bins[3], T(0, 25.6, 0) @ R(180, "Z"), 6.4, 13.5, 11)
    conduits(bins[2], T(0, 20.2, 0), 7.2, 14.5, 9)
    lathe(bins[2], [(14, -19.3), (13, -20.5), (6, -20.5)], [SHADE, STEEL], 8)
    for i in range(18):
        a = math.radians(20 * i)
        beam(bins[4], I, (11 * math.cos(a), 11 * math.sin(a), -20.4), (12 * math.cos(a), 12 * math.sin(a), -17.5 - rnd.random() * 2), .4, STEEL if i % 2 else SOOT, .15)
    for k, s, z in ((5, 1, 21.0), (5, 1, -9.4), (6, -1, 16.6), (6, -1, -3.0)):
        M = frame_at((s * 20.2, 0, z), (-s, 0, 0))
        rubble(bins[k], M, 2.9, 4.8, 3.2, 0, 2.4)    # two decks with their frames and rooms, open to the break
        conduits(bins[k], M, 2.4, 3.8, 7)
        for i in range(8):
            a = 2 * math.pi * i / 8
            beam(bins[k], M, (3.4 * math.cos(a), -.8, 2.6 * math.sin(a)), (3.5 * math.cos(a) + rnd.uniform(-.4, .4), rnd.uniform(.5, 2.0), 2.7 * math.sin(a) + rnd.uniform(-.4, .4)), .30, SOOT if i % 2 else STEEL, .10)
    for k, z in ((5, 5.8), (6, 6.8)):                # a torn length of yoke still ties each pair of piers together
        s = 1 if k == 5 else -1
        for y in (-1.6, 1.6):
            beam(bins[k], I, (s * 24, y, z - 13), (s * 24, y, z + 13), .8, STEEL)
        for i in range(8):
            beam(bins[k], I, (s * 24, -1.6 if i % 2 else 1.6, z - 12 + i * 3), (s * 24, 1.6 if i % 2 else -1.6, z - 9 + i * 3), .4, BRASS)
    for i, ((name, _, drift, tumble), bm) in enumerate(zip(PIECES, bins)):
        co = [v.co for v in bm.verts]
        mid = Vector([(min(c[a] for c in co) + max(c[a] for c in co)) / 2 for a in range(3)])
        piece = empty(f"Piece_{i + 1:02d}", root, 10, mid + Vector(drift))
        slim(bm)
        ends = (("deck", "hall"), ("deck", "hall"), ("deck", "stern"), ("stern",), ("keel",), (), ())[i]
        for key in ends:                             # rows of corners beside each break carry the fading soot
            c, n = CUTS[key]
            for d in (-7, -3.5, 3.5, 7):
                bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], dist=1e-4, plane_co=c + n * d, plane_no=n)

        def clean(p):
            d = min([abs((p - CUTS[k][0]).dot(CUTS[k][1])) for k in ends] or [abs(p.x) - 19])
            return .42 + .58 * fade((d - .8) / 7 + .22 * noise.noise(p * .35) + .10 * noise.noise(p * 1.1))
        ob = finish(bm, f"Wreck_{name}", piece)
        held, ob.matrix_world = ob.matrix_world.copy(), I
        paint(ob, clean)
        ob.matrix_world = held
        for v in ob.data.vertices:
            v.co -= mid
        ob.data.update()
        step = max(len(ob.data.vertices) // 1500, 1)
        full = hull(f"Collision_Piece_{i + 1:02d}", piece, [v.co for v in ob.data.vertices][::step])
        if len(full.data.polygons) > 250:
            mod = full.modifiers.new("Thin", "DECIMATE")
            mod.ratio = 250 / len(full.data.polygons)
            dg = bpy.context.evaluated_depsgraph_get()
            thin = bpy.data.meshes.new_from_object(full.evaluated_get(dg))
            full.modifiers.clear()
            full.data = thin
        piece.rotation_euler = [math.radians(a) for a in tumble]
    return root


def tidy(root):
    group = [root, *root.children_recursive]
    unwrap([o for o in group if o.type == "MESH" and not helper(o)])
    return group


def main():
    scene = begin()
    parts = load()
    ship = damaged([(n, b.copy()) for n, b in parts])
    g1 = tidy(ship)
    export("damage/compound_interest_damaged.glb", g1, "ACTIVE")
    print("BUILD OK damaged triangles", count(g1), "materials", len({m.name for o in solids(g1) for m in o.data.materials}))
    hulk = wreck(parts)
    g2 = tidy(hulk)
    export("damage/compound_interest_wreck.glb", g2, "ACTIVE")
    print("BUILD OK wreck triangles", count(g2), "pieces", len([o for o in g2 if o.name.startswith("Piece_")]))
    bpy.context.view_layer.update()
    trees = {o.name: tree(o) for o in solids(g2)}
    names = sorted(trees)
    print("CHECK wreck pieces touching:", [(a, b) for i, a in enumerate(names) for b in names[i + 1:] if trees[a].overlap(trees[b])] or "none")
    show_soot()
    studio(1.15)
    for name, loc, target, lens, show in (("31_damaged", (136, -168, 42), (0, -4, 7), 36, g1), ("32_wreck", (215, -275, 75), (2, 0, 9), 36, g2),
                                          ("draft_breach", (42, -56, 30), (15, -22, 21), 45, g1), ("draft_wreck_break", (70, -70, 60), (0, 0, 14), 45, g2),
                                          ("draft_wreck_drive", (40, 10, 6), (14, 66, -10), 40, g2), ("draft_wreck_piers", (14, -44, 22), (52, -8, 8), 40, g2), ("draft_wreck_stbd", (-14, -40, 20), (-54, 4, 8), 40, g2), ("draft_brow", (52, -76, 44), (12, -30, 33), 45, g1)):
        if ONLY and name not in ONLY or not ONLY and name.startswith("draft"):
            continue
        for o in g1 + g2:
            o.hide_render = o not in show or helper(o)
        aim(loc, target, lens)
        shoot(name)


if __name__ == "__main__":
    main()
