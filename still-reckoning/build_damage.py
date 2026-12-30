"""Damage states of Still Reckoning, made from the finished ship file.

Run after build_ship.py: python ../tools/run_blender.py build_damage.py [draft] [none | 31_damaged 32_wreck]
Writes damage/still_reckoning_damaged.glb, damage/still_reckoning_wreck.glb and renders/31_damaged, 32_wreck.
"""
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_ship as kit
from build_ship import CHAR, COMP, CREW, GOLD, HULL, MATS, WORKS, beam, box, empty, finish, tube

scene = kit.scene
rnd = random.Random(7)
MATS += [kit.material("Burnt metal", (.014, .012, .011), .2, .85), kit.material("Torn metal", (.30, .27, .24), .9, .45), kit.material("Embers", (1.0, .26, .05), 0, .6, 5.0),
         kit.material("Dead light", (.05, .045, .04), 0, .35)]
BURNT, TORN, EMBER, DEAD = range(len(MATS) - 4, len(MATS))


def load():
    """The intact ship as plain meshes, without clips."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(kit.HERE, "still_reckoning.glb"))
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        o.animation_data_clear()
    bpy.context.view_layer.update()
    top = next(o for o in new if o.parent is None and o.type == "EMPTY")
    return top, new


def weld(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0008)
    bm.to_mesh(ob.data)
    bm.free()


def local_index(ob, mat):
    if mat.name not in ob.data.materials:
        ob.data.materials.append(mat)
    return ob.data.materials.find(mat.name)


def breach(parent, ob, hull, y, v, ry, rz, depth, seed):
    """An irregular hole with the ship's real structure inside: decks across, frames along the skin, pipes and cable runs."""
    c = hull.skin(y, v)
    z0 = c.z
    out = hull.out
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1)
    for q in bm.verts:
        n = noise.noise(q.co * 1.7 + Vector((seed, 0, 0))) * .34 + noise.noise(q.co * 4.5 + Vector((0, seed, 0))) * .20
        d = q.co * (1 + n)
        q.co = Vector((c.x + d.x * depth, y + d.y * ry, z0 + d.z * rz))
    for f in bm.faces:
        f.material_index = BURNT
    tool = finish(bm, "cutter", None)
    weld(ob)
    mod = ob.modifiers.new("Cut", "BOOLEAN")
    mod.object, mod.operation, mod.solver = tool, "DIFFERENCE", "EXACT"
    mod.material_mode = "TRANSFER"
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier="Cut")
    shape = BVHTree.FromPolygons([w.co.copy() for w in tool.data.vertices], [tuple(p.vertices) for p in tool.data.polygons])
    bpy.data.objects.remove(tool)
    ob.data.set_sharp_from_angle(angle=math.radians(30))
    bm = bmesh.new()
    inward = -out

    def wall(p, d, far=30):
        hit = shape.ray_cast(p, d, far)[0]
        return (hit - p).length if hit else 0
    # decks: every 3 m along the ship, broken off short of the skin
    first = math.ceil((y - ry) / 3) * 3
    for k in range(12):
        yy = first + 3 * k
        if yy > y + ry:
            break
        inner, outer = [], []
        for j in range(17):
            z = z0 + rz * 1.25 * (2 * j / 16 - 1)
            p = Vector((c.x - out.x * .9, yy, z))
            skin = hull.skin(yy, hull.v(yy, z)).x
            a = wall(p, inward)
            if a < .3:
                continue
            inner.append(Vector((p.x + inward.x * (a + .15), yy, z)))
            outer.append(Vector((skin - out.x * (.6 + 1.6 * rnd.random() ** 2), yy, z)))
        if len(inner) < 3:
            continue
        loop = inner + outer[::-1]
        kit.ring_loft(bm, [[p + Vector((0, dy, 0)) for p in loop] for dy in (0, .16)], [COMP])
        for a, b in zip(outer, outer[1:]):
            beam(bm, a + Vector((0, .08, 0)), b + Vector((0, .08, 0)), .10, TORN)
        for j in range(2, len(inner) - 1, 4):               # partition walls and door frames between decks
            p = inner[j]
            w = min(3.4, abs(outer[j].x - p.x) * .8)
            box(bm, (min(p.x, p.x + out.x * w), yy - 2.84, p.z - .05), (max(p.x, p.x + out.x * w), yy, p.z + .05), HULL)
        if k % 2:
            m = inner[len(inner) // 2]
            box(bm, (m.x + out.x * .3, yy - .09, m.z - 1.4), (m.x + out.x * .7, yy - .05, m.z + 1.4), EMBER)
    # frames that follow the skin; the middle ones are snapped
    for k, yy in enumerate(kit.span(y - ry * .85, y + ry * .85, 6)):
        zs = kit.span(z0 - rz * 1.1, z0 + rz * 1.1, 12)
        gap = rnd.uniform(-.4, .4) * rz + z0
        width = rz * (.75 if k in (2, 3, 4) else .2)
        pts = [hull.skin(yy, hull.v(yy, z), .30) for z in zs]
        for a, b in zip(pts, pts[1:]):
            if abs((a.z + b.z) / 2 - gap) > width / 2:
                beam(bm, a, b, .22, COMP, None, .34)
    for k in range(6):                     # pipes and cable trays along the ship, some cut through
        z = z0 + rz * rnd.uniform(-.75, .75)
        x = c.x + inward.x * depth * rnd.uniform(.45, .85)
        cut = y + ry * rnd.uniform(-.5, .5)
        r = rnd.choice((.10, .15, .22))
        for a, b in ((y - ry * 1.05, cut - .5), (cut + .7, y + ry * 1.05)):
            if b - a > .5:
                tube(bm, (x, a, z), (x, b, z), r, r, GOLD if k % 2 else HULL, None, 10)
        tube(bm, (x, cut - .5, z), (x + out.x * .7, cut - .1, z - .4), r, r * .7, TORN, None, 10)
    # petals of hull plate bent outward round the rim
    n = 22
    for k in range(n):
        a = math.tau * (k + rnd.uniform(-.3, .3)) / n
        def rim(s):
            yy, zz = y + math.cos(a + s) * ry, z0 + math.sin(a + s) * rz
            for _ in range(8):             # walk to the real edge of the hole
                p = hull.skin(yy, max(-.98, min(.98, hull.v(yy, zz))))
                inside = shape.ray_cast(p, out)[0] is not None and shape.ray_cast(p, -out)[0] is not None
                g = 1.05 if inside else .97
                yy, zz = y + (yy - y) * g, z0 + (zz - z0) * g
            return hull.skin(yy, max(-.98, min(.98, hull.v(yy, zz))))
        p, q = rim(-.10), rim(.10)
        mid = (p + q) / 2
        lean = (Vector((0, y, z0)) - Vector((0, mid.y, mid.z))).normalized()
        tip = mid + lean * rnd.uniform(.3, 1.2) + out * rnd.uniform(.3, 1.3)
        off = out * .07
        vs = [bm.verts.new(w) for w in (p, q, tip, p + off, q + off, tip + off)]
        for f in ((0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)):
            face = bm.faces.new([vs[i] for i in f])
            face.material_index = TORN if k % 3 else BURNT
    return finish(bm, f"BreachStructure_{seed}", parent)


def soot_material():
    m = kit.material("Soot", (.010, .009, .008), 0, .95)
    g = np.linspace(-1, 1, 256)
    x, y = np.meshgrid(g, g)
    a, r = np.arctan2(y, x), np.hypot(x, y)
    rays = sum(np.sin(a * k + p) for k, p in ((3, .4), (7, 1.9), (11, 4.0), (19, 2.2))) / 4
    alpha = np.clip(1.25 - r * (1.35 - .35 * rays), 0, 1) ** 1.4 * .93 * (r < .985)
    img = bpy.data.images.new("soot", 256, 256, alpha=True)
    img.alpha_mode = "STRAIGHT"
    px = np.zeros((256, 256, 4), np.float32)
    ash = np.exp(-((r - .62 - .10 * rays) / .13) ** 2)             # black at the heart, a pale burnt halo round it
    for c, tint in enumerate((.62, .52, .43)):
        px[..., c] = .06 + (tint - .06) * ash
    px[..., 3] = np.clip(np.maximum(alpha, ash * .55 * (r < .97)), 0, 1)
    img.pixels.foreach_set(px.ravel())
    img.pack()
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = img
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    m.surface_render_method = "BLENDED"
    return m


def soot(parent, tree, mat, hull, y, v, ry, rz, drift, n):
    """Scorch laid on whatever is really there: a grid dropped onto the hull along X, trailing toward the stern."""
    c = hull.skin(y, v)
    grid = []
    for i in range(15):
        row = []
        for j in range(15):
            a, b = 2 * i / 14 - 1, 2 * j / 14 - 1
            q = Vector((hull.side * 40, y + drift + a * ry, c.z + b * rz))
            hit = tree.ray_cast(q, -hull.out)
            x = hit[0].x if hit[0] and abs(hit[0].x) > abs(c.x) * .45 else hull.skin(q.y, max(-.99, min(.99, hull.v(q.y, q.z)))).x
            row.append(Vector((x + hull.side * .05, q.y, q.z)))
        grid.append(row if hull.side > 0 else row)
    if hull.side < 0:
        grid = [r[::-1] for r in grid]
    kit.sheet(f"Scorch_{n:02d}", parent, grid, mat)


def damaged():
    top, parts = load()
    top.name = "StillReckoning_Damaged"
    by = {o.name.split(".")[0]: o for o in parts}
    crew, works = by["CrewHull"], by["WorksHull"]
    holes = [(works, WORKS, 24, .10, 10.0, 6.4, 5.0, 3), (crew, CREW, -38, .30, 4.2, 3.4, 2.4, 5), (crew, CREW, 33, .42, 5.0, 3.6, 3.2, 8), (works, WORKS, -30, .52, 4.2, 2.6, 3.2, 11)]
    # systems lost near the holes: radiators torn off, whatever hung in the opening gone
    for o in list(parts):
        if o.type == "MESH" and o.name.startswith("Radiator_") and o.matrix_world.translation.x > 0 and abs(o.matrix_world.translation.y - 24) < 22:
            for child in list(o.children):
                bpy.data.objects.remove(child)
            bpy.data.objects.remove(o)
            print("BUILD radiator torn off")
            break
    parts = [top, *top.children_recursive]
    dead = 0
    for o in parts:
        if o.type != "MESH" or o in (crew, works) or o.name.startswith(("Collision_", "Trigger_")):
            continue
        names = [m.name.split(".")[0] if m else "" for m in o.data.materials]
        lit = {i for i, n in enumerate(names) if n in ("Cabin light", "Ivory light")}
        slot = local_index(o, MATS[DEAD]) if lit else None
        mw = o.matrix_world
        bm = bmesh.new()
        bm.from_mesh(o.data)
        gone = []
        for f in bm.faces:
            p = mw @ f.calc_center_median()
            for ob, hull, y, v, ry, rz, depth, seed in holes:
                c = hull.skin(y, v)
                if p.x * hull.side > 0 and ((p.y - y) / (ry * 1.02)) ** 2 + ((p.z - c.z) / (rz * 1.02)) ** 2 < 1:
                    gone.append(f)
                    break
            else:
                if f.material_index in lit:
                    dark = p.x > 0 and p.y > -4 or p.x < 0 and (p.y < -30 or 24 < p.y < 44) or abs(p.x) < 2.4 and (int(p.y // 9) % 3 != 0)
                    if dark or rnd.random() < .12:
                        f.material_index = slot
                        dead += 1
        if gone and not o.name.startswith("SuitRack"):
            bmesh.ops.delete(bm, geom=gone, context="FACES")
        bm.to_mesh(o.data)
        bm.free()
    print("BUILD lights out", dead)
    for ob, hull, *hole in holes:
        breach(top, ob, hull, *hole)
    dg = bpy.context.evaluated_depsgraph_get()
    vs, fs = [], []
    for o in (crew, works):
        k = len(vs)
        vs += [o.matrix_world @ q.co for q in o.data.vertices]
        fs += [tuple(i + k for i in p.vertices) for p in o.data.polygons]
    tree = BVHTree.FromPolygons(vs, fs)
    mat = soot_material()
    n = 0
    for ob, hull, y, v, ry, rz, depth, seed in holes:
        n += 1
        soot(top, tree, mat, hull, y, v, ry * 2.6, rz * 1.9, ry * .7, n)
    for hull, y, v, r in ((WORKS, -6 - 24, -.35, 2.6), (WORKS, 44, -.2, 3.4), (CREW, 2, .1, 3.2), (CREW, 50, -.3, 3.0), (WORKS, 9, .62, 2.2), (CREW, -52, -.1, 1.8)):    # glancing hits
        n += 1
        soot(top, tree, mat, hull, y, v, r * 1.5, r, .4, n)
    finish_up(top, "still_reckoning_damaged.glb")
    return top


def finish_up(top, name):
    for o in top.children_recursive:
        if o.type == "MESH" and not o.data.uv_layers and not o.name.startswith(("Collision_", "Trigger_")):
            kit.unwrap(o)
    kit.ANIMATED.clear()
    kit.export(top, os.path.join("damage", name), 2)
    print("BUILD", name, "triangles", kit.triangles(top.children_recursive))


def wreck():
    """Broken along three jagged breaks into six pieces, each with plate thickness, broken decks and trailing pipes."""
    source, parts = load()

    def rough(p):                          # the break wanders by a few meters
        return 2.6 * noise.noise(Vector((p.z * .35, p.x * .3, 1.7))) + 1.2 * noise.noise(Vector((p.z * 1.1, p.x, 5.1)))

    def piece(p):
        y = p.y + rough(p)
        if abs(p.x) <= 2.15 and y > -30:
            return 6
        if p.x < 0:
            return 1 if y < -27 else 2 if y < 20 else 3
        return 4 if y < -3 else 5
    names = {1: "Crew hull, bow and bridge", 2: "Crew hull, middle", 3: "Crew hull, stern", 4: "Works hull, bow and bay", 5: "Works hull, stern", 6: "Drive channel"}
    soup = {k: bmesh.new() for k in names}
    mats = []
    for o in parts:
        if o.type != "MESH" or o.name.startswith(("Collision_", "Trigger_", "BayField", "Airlock_01_Room", "Airlock_02_Room", "SuitRack")):
            continue
        me = o.data
        shell = o.name.startswith(("CrewHull", "WorksHull"))
        if shell:
            weld(o)
            mod = o.modifiers.new("Plate", "SOLIDIFY")       # real plate, so a broken edge shows its thickness
            mod.thickness, mod.offset = .32, -1
            mod.use_rim = True
        index = []
        for m in me.materials:
            base = m.name.split(".")[0]
            if base in ("Cabin light", "Ivory light", "Port light", "Starboard light", "Stern light"):
                m = MATS[DEAD]
            else:
                m = next((q for q in MATS if q.name == base), m)
            if m not in mats:
                mats.append(m)
            index.append(mats.index(m))
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.transform(o.matrix_world)
        if shell:                          # finer faces near the breaks, for a torn line instead of a stepped one
            near = [e for e in bm.edges if min(abs((e.verts[0].co.y + e.verts[1].co.y) / 2 - b) for b in ((-27, 20) if o.name.startswith("Crew") else (-3,))) < 7 and e.calc_length() > .9]
            bmesh.ops.subdivide_edges(bm, edges=near, cuts=1, use_grid_fill=True)
        for f in bm.faces:
            f.material_index = index[f.material_index] if index else 0
        for k in names:
            c = bm.copy()
            bmesh.ops.delete(c, geom=[f for f in c.faces if piece(f.calc_center_median()) != k], context="FACES")
            if c.faces:
                if shell:
                    bmesh.ops.recalc_face_normals(c, faces=c.faces)
                    geo = bmesh.ops.solidify(c, geom=list(c.faces), thickness=.3)
                tmp = bpy.data.meshes.new("tmp")
                c.to_mesh(tmp)
                soup[k].from_mesh(tmp)
                bpy.data.meshes.remove(tmp)
            c.free()
        bm.free()
    base = len(mats)
    mats += [m for m in (MATS[COMP], MATS[HULL], MATS[GOLD], MATS[TORN], MATS[BURNT], MATS[EMBER]) if m not in mats]
    ix = {k: mats.index(MATS[k]) for k in (COMP, HULL, GOLD, TORN, BURNT, EMBER)}
    for hull, y, sides in ((CREW, -27, (1, 2)), (CREW, 20, (2, 3)), (WORKS, -3, (4, 5))):
        for k, d in zip(sides, (-1, 1)):   # what shows in each broken end: decks, frames, bulkhead, pipes
            bm = soup[k]
            for step in range(1, 4):
                yy = y + d * (3.2 * step - 1.2)
                ring = [p for p in hull.ring(yy, .36, 20)]
                if step < 3:               # broken deck: only part of it is left
                    mid = sum(ring, Vector()) / len(ring)
                    lo, hi = min(p.z for p in ring), max(p.z for p in ring)
                    split = lo + (hi - lo) * rnd.uniform(.35, .7)
                    keep = [p for p in ring if (p.z < split) == (step == 1)]
                    a, b = keep[0], keep[-1]
                    edge = [b.lerp(a, t) + Vector((0, 0, rnd.uniform(-1.4, 1.4))) for t in (.2, .4, .6, .8)]
                    ring = keep + edge
                kit.ring_loft(bm, [[p + Vector((0, q, 0)) for p in ring] for q in (0, .18)], [ix[COMP] if step < 3 else ix[BURNT]])
                pts = hull.ring(yy + d * .9, .40, 24)
                for a, b in zip(pts, pts[1:]):
                    beam(bm, a, b, .20, ix[TORN] if step == 1 else ix[COMP], None, .32)
            lo, hi, th = hull.at(y)
            for q in range(9):
                z, x = rnd.uniform(lo * .7, hi * .7), hull.side * (kit.GAP + rnd.uniform(.8, th * .62))
                r = rnd.choice((.09, .14, .24))
                end = y - d * rnd.uniform(-1.5, 1.6)
                tube(bm, (x, y + d * 8.6, z), (x, end, z), r, r, ix[GOLD] if q % 3 == 0 else ix[HULL], None, 10)
                tube(bm, (x, end, z), (x + rnd.uniform(-.5, .5), end - d * rnd.uniform(.5, 1.6), z + rnd.uniform(-.7, .7)), r, r * .6, ix[TORN], None, 10)
            for q in range(3):
                z = lo * .5 + (hi - lo) * .28 * q
                box(bm, (hull.side * 4.0 - .5, y + d * 8.1, z - .1), (hull.side * 4.0 + .5, y + d * 8.4, z + .1), ix[EMBER])
    shift = {1: ((-13, -21, 8), (14, -9, 22)), 2: ((-9, -2, -4), (-6, 5, -12)), 3: ((-16, 21, 9), (10, 16, 9)), 4: ((15, -16, -7), (-12, 10, -20)), 5: ((14, 14, 5), (9, -14, 11)), 6: ((3, 6, 24), (22, 4, 6))}
    top = empty("StillReckoning_Wreck", None, 20)
    for k, bm in soup.items():
        c = sum((q.co for q in bm.verts), Vector()) / len(bm.verts)
        bmesh.ops.translate(bm, verts=bm.verts, vec=-c)
        me = bpy.data.meshes.new(f"Piece_{k:02d}")
        bm.to_mesh(me)
        used = sorted({p.material_index for p in me.polygons})
        for i in used:
            me.materials.append(mats[i])
        for p in me.polygons:
            p.material_index = used.index(p.material_index)
        ob = bpy.data.objects.new(f"Piece_{k:02d}", me)
        bpy.context.collection.objects.link(ob)
        me.set_sharp_from_angle(angle=math.radians(30))
        ob.parent = top
        ob["part"] = names[k]
        move, turn = shift[k]
        ob.location = c + Vector(move)
        ob.rotation_euler = [math.radians(a) for a in turn]
        pts = [q.co.copy() for q in list(bm.verts)[::max(1, len(bm.verts) // 700)]]
        bm.free()
        kit.convex(f"Collision_Piece_{k:02d}", ob, pts)
        kit.unwrap(ob)
    for o in parts:
        bpy.data.objects.remove(o)
    finish_up(top, "still_reckoning_wreck.glb")
    return top


def main():
    a = damaged()
    b = wreck()
    if kit.VIEWS == ["none"]:
        print("BUILD OK")
        return
    cam = kit.space_scene()
    cam.data.clip_start = .5
    for name, top, other, view in (("31_damaged", a, b, (60, 13, 272, (2, -2, 0))), ("32_wreck", b, a, (44, 20, 320, (0, 0, 4)))):
        if kit.VIEWS and name not in kit.VIEWS:
            continue
        for o in top.children_recursive:
            o.hide_render = o.name.startswith(("Collision_", "Trigger_"))
        for o in other.children_recursive:
            o.hide_render = True
        kit.aim(cam, *view)
        kit.shoot(name)
    print("BUILD OK")


if __name__ == "__main__":
    main()
