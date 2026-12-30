"""The hurt ones: a damaged Slow and Certain and a derelict Kitchen Table.
run_blender.py damage.py freighter|derelict [noexport] [draft] [views=...] [out=...]"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from civkit import *
import shapes

import freighter
import trader

EMBER, INNARDS = 13, 14


def sooty():
    """Soot lives in vertex colors, which multiply each paint."""
    for m in bpy.data.materials:
        b = m.node_tree.nodes.get("Principled BSDF") if m.use_nodes else None
        if not b or m.name in ("Glass", "Invisible helper"):
            continue
        nt = m.node_tree
        col, mix = nt.nodes.new("ShaderNodeVertexColor"), nt.nodes.new("ShaderNodeMix")
        col.layer_name = "Soot"
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs["Factor"].default_value = 1
        a, c = [s for s in mix.inputs if s.type == "RGBA"][:2]
        c.default_value = b.inputs["Base Color"].default_value
        nt.links.new(col.outputs["Color"], a)
        nt.links.new([s for s in mix.outputs if s.type == "RGBA"][0], b.inputs["Base Color"])


def noise(p, s):
    from mathutils import noise as n
    return n.noise(p / s) * .6 + n.noise(p / s * 2.7) * .3 + n.noise(p / s * 6.1) * .1


def refine(ob, holes, everywhere=0, fine=.45):
    """Smaller faces round each hole, so that soot can fade outward smoothly."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for _ in range(4):
        long = [e for e in bm.edges if everywhere and e.calc_length() > everywhere or any(((e.verts[0].co + e.verts[1].co) / 2 + ob.matrix_world.translation - c).length < r * 1.9 and e.calc_length() > r * fine
                                           for c, r, _ in holes)]
        if not long:
            break
        bmesh.ops.triangulate(bm, faces=list({f for e in long for f in e.link_faces if len(f.verts) > 4}))
        long = [e for e in bm.edges if everywhere and e.calc_length() > everywhere or any(((e.verts[0].co + e.verts[1].co) / 2 + ob.matrix_world.translation - c).length < r * 1.9 and e.calc_length() > r * fine
                                           for c, r, _ in holes)]
        bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=True)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.to_mesh(ob.data)
    bm.free()


def bite(ob, c, r, seed=1, fine=.24):
    """Tears a ragged piece out of fittings made of many overlapping solids, where a clean cut is not possible."""
    c = Vector(c)
    refine(ob, [(c, r, 1)], fine=fine)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    q = ob.matrix_world.translation
    out = [f for f in bm.faces if (f.calc_center_median() + q - c).length < r * (1 + .28 * noise(f.calc_center_median() + q + Vector((seed, 0, 0)), r * .5))]
    bmesh.ops.delete(bm, geom=out, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()


def stain(objects, holes, age=0.0):
    """holes: (centre, radius, strength). Soot is black at the hole and thins to nothing; age greys everything unevenly."""
    for ob in objects:
        if ob.type != "MESH" or is_helper(ob):
            continue
        if ob.data.users > 1:
            ob.data = ob.data.copy()
        me = ob.data
        if "Soot" not in me.color_attributes:
            me.color_attributes.new("Soot", "FLOAT_COLOR", "POINT")
        vals = np.ones((len(me.vertices), 4), np.float32)
        w = ob.matrix_world
        inside = ob.name.startswith(("Breach", "Broken", "Spilled", "Kitchen", "Adrift"))   # what the hole shows must stay readable
        deep = np.ones(len(me.vertices), bool)
        for f in me.polygons:
            if ob.data.materials[f.material_index].name != "Innards":
                deep[list(f.vertices)] = False
        skin = np.zeros(len(me.vertices), bool)
        for f in me.polygons:
            if ob.data.materials[f.material_index].name.startswith("Livery"):
                skin[list(f.vertices)] = True
        for i, v in enumerate(me.vertices):
            p = w @ v.co
            k = 1.0
            for c, r, s in holes:
                d = (p - c).length / r
                if d < 3.2:
                    t = max(0, min(1, (d - .75 + .45 * noise(p, r * .8)) / 1.5))
                    k *= 1 - s * (.30 if deep[i] or inside and not skin[i] else .90) * (1 - t * t * (3 - 2 * t))
            if age:
                k *= 1 - age * (.55 + .8 * max(0, noise(p, 3.0) + .15))
            vals[i, :3] = max(k, .03)
        me.color_attributes["Soot"].data.foreach_set("color", vals.ravel())
        me.color_attributes.active_color_name = "Soot"
        me.color_attributes.render_color_index = me.color_attributes.find("Soot")


def jagged(c, r, squash=(1, 1, 1), seed=1, detail=2):
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1)
    for v in bm.verts:
        k = r * rng.uniform(.74, 1.16)
        v.co = Vector(c) + Vector((v.co.x * squash[0], v.co.y * squash[1], v.co.z * squash[2])) * k
    for f in bm.faces:
        f.material_index = INNARDS
    return bm


def torn(bm, q, n, size, rng, mat=LIV, thick=.10):
    """A petal of hull plate bent outward from the edge of a hole."""
    m = frame_on(q, n) @ R(rng.uniform(-40, 40), "Z")
    w, l = size * rng.uniform(.5, .9), size * rng.uniform(.7, 1.3)
    rows = []
    for u, h, k in ((-.15, -.05, 1), (.35, .10, .85), (.75, .38, .6), (1, .72, .25)):
        rows.append([bm.verts.new(m @ Vector((x * w * k / 2, u * l, h * l + rng.uniform(-.04, .04) * size))) for x in (-1, 0, 1)])
    back = [[bm.verts.new(v.co - Vector(n) * thick) for v in r] for r in rows]
    for a, s in ((rows, 1), (back, -1)):
        for i in range(3):
            for j in range(2):
                f = [a[i][j], a[i][j + 1], a[i + 1][j + 1], a[i + 1][j]]
                bm.faces.new(f if s > 0 else f[::-1]).material_index = mat if s > 0 else METAL


def ragged_plate(bm, x0, x1, y0, y1, z, t, edge, rng, mat):
    """Deck plate with one torn edge. edge is 'x+' or 'x-': the side facing the hole."""
    n = 9
    ys = np.linspace(y0, y1, n)
    xs = [(x1 if edge == "x+" else x0) - (1 if edge == "x+" else -1) * rng.uniform(0, .32) * abs(x1 - x0) for _ in ys]
    back = x0 if edge == "x+" else x1
    top = [bm.verts.new((x, y, z + rng.uniform(-.12, .05) * t * 3)) for x, y in zip(xs, ys)] + [bm.verts.new((back, y, z)) for y in reversed(ys)]
    low = [bm.verts.new(v.co - Vector((0, 0, t))) for v in top]
    fs = [bm.faces.new(top), bm.faces.new(low[::-1])]
    for i in range(len(top)):
        j = (i + 1) % len(top)
        fs.append(bm.faces.new((top[i], low[i], low[j], top[j])))
    for f in fs:
        f.material_index = mat
    bmesh.ops.recalc_face_normals(bm, faces=fs)


def cable(bm, p, d, l, rng, r=.05, mat=DARK):
    """Loose cable that hangs out into space in a lazy curve."""
    p, d = Vector(p), Vector(d).normalized()
    side = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
    pts = [p + d * l * u + side * l * .22 * math.sin(3.2 * u + side.x) * u for u in np.linspace(0, 1, 7)]
    for a, b in zip(pts, pts[1:]):
        rod(bm, a, b, r, mat, 5)


def wound(ob, h, sg, y, z, r, depth, seed, decks, parent, skin=LIV, clean=True):
    """Opens a flank and shows what is behind it: decks, frames, pipes, cables, and a few things still hot."""
    rng = random.Random(seed)
    p, n = h.side(y, sg, z)
    bm = bmesh.new()
    inx, outx = p.x - sg * depth * 1.02, p.x - sg * r * .18
    if clean:
        carve(ob, [jagged(p - n * depth * .25, 1.0, (depth, r * 1.15, r), seed)])
    else:                                                                # torn skin, with the next bulkhead behind it
        bite(ob, p, r * 1.02, seed)
        block(bm, *sorted((inx - sg * .5, inx)), y - r * 1.5, y + r * 1.5, z - r * 1.35, z + r * 1.2, INNARDS)
        near = p.x - sg * r * .30
        block(bm, *sorted((inx, near)), y - r * 1.5, y + r * 1.5, z - r * 1.35, z - r * 1.25, INNARDS)
        for e in (-1, 1):
            block(bm, *sorted((inx, near)), *sorted((y + e * r * 1.4, y + e * r * 1.5)), z - r * 1.35, z + r * 1.2, INNARDS)
        for k in range(7):
            yy = y - r * 1.2 + k * r * .4
            block(bm, *sorted((inx, inx + sg * .35)), yy - .2, yy + .2, z - r * 1.3, z + r * 1.15, METAL)
    for dz in decks:
        half = r * 1.12 * math.sqrt(max(1 - ((dz - z) / (r * 1.05)) ** 2, .05))
        a, b = sorted((inx, outx))
        ragged_plate(bm, a, b, y - half, y + half, dz, .28, "x+" if sg > 0 else "x-", rng, GREY)
        for k in range(4):                                               # beams under each deck
            yy = y - half * .8 + k * half * .53
            beam(bm, (inx, yy, dz - .5), (outx - sg * rng.uniform(0, .3) * depth, yy, dz - .5 + rng.uniform(-.15, .15)), .22, .42, METAL)
        pipe(bm, [(inx + sg * 1.0, y - half, dz - .8), (inx + sg * 1.0, y + half * .3, dz - .8), (inx + sg * 2.2, y + half * .55, dz - 1.0)], .16, TRIM, 7)
        pipe(bm, [(inx + sg * 1.6, y - half * .95, dz - .9), (inx + sg * 1.6, y + half * .1, dz - .9)], .10, METAL, 6)
    for k in range(5):                                                   # hull frames, bent where the skin went
        yy = y - r * .95 + k * r * .475
        hh = r * math.sqrt(max(1 - ((yy - y) / (r * 1.15)) ** 2, .02))
        pts = [h.side(yy, sg, z + hh * u)[0] - n * (.45 + rng.uniform(0, .5) * (1 - abs(u))) for u in np.linspace(-1.02, 1.02, 7)]
        gap = rng.randrange(2, 5)
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            if i != gap:
                beam(bm, a, b, .30, .50, METAL, n)
    for k in range(9):
        a = 2 * math.pi * (k + rng.uniform(-.3, .3)) / 9
        q, qn = h.side(y + math.cos(a) * r * 1.03, sg, z + math.sin(a) * r * .92)
        out = (q - p).normalized()
        m = Vector(qn) * .8 + out * .2
        torn(bm, q, m.normalized(), r * .42, rng, skin)
    for k in range(8):
        q = Vector((outx - sg * rng.uniform(0, depth * .5), y + rng.uniform(-.8, .8) * r, z + rng.uniform(-.7, .7) * r))
        cable(bm, q, n + Vector((0, rng.uniform(-.7, .7), rng.uniform(-.7, .3))), rng.uniform(.5, 1.1) * r, rng)
    for k in range(6):
        q = Vector((inx + sg * rng.uniform(.3, depth * .5), y + rng.uniform(-.7, .7) * r, rng.choice(decks) - .35))
        box(bm, T(q) @ R(rng.uniform(0, 90), "Y"), (.12, rng.uniform(.6, 1.6), .12), EMBER)
    part(bm, f"Breach_{seed:02d}", parent)
    return p - n * depth * .15


def dark_windows(objects, share):
    """Puts out most cabin lights."""
    for ob in objects:
        if ob.type != "MESH":
            continue
        names = [m.name if m else "" for m in ob.data.materials]
        if "Cabin_Light" not in names:
            continue
        if ob.data.users > 1:
            ob.data = ob.data.copy()
        if "Window_Off" not in names:
            ob.data.materials.append(MATS[OFF])
            names.append("Window_Off")
        a, b = names.index("Cabin_Light"), names.index("Window_Off")
        for f in ob.data.polygons:
            if f.material_index == a and random.random() < share:
                f.material_index = b


def gone(*names):
    for n in names:
        o = bpy.data.objects.get(n)
        if o:
            for c in list(o.children_recursive):
                animated.pop(c, None)
                bpy.data.objects.remove(c)
            animated.pop(o, None)
            bpy.data.objects.remove(o)


def thin(ob, ratio):
    """Merges the smallest bevels, to make room for the wreckage."""
    m = ob.modifiers.new("Thin", "DECIMATE")
    m.ratio = ratio
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ob.modifiers.clear()
    me.validate()
    ob.data = me


def damaged_freighter():
    ship = freighter.build()
    for o in [*ship.solo.children_recursive, ship.solo]:                 # the loose sample units belong to the whole ship only
        animated.pop(o, None)
        bpy.data.objects.remove(o)
    root, H = ship.root, freighter.shapes.freighter()
    root.name = ship.name = "slow_and_certain_damaged"
    O = bpy.data.objects
    gone("Lifeboat_01", "Cargo_05", "Cargo_07", "Drive_Glow_01", "FTL_Glow_02", "Clamp_07", "Cargo_10", "Cargo_13", "Clamp_10", "Clamp_13")
    for n, k in (("Keel", .66), ("Command_Fittings", .72), ("Thrusters", .8)):
        thin(O[n], k)
    rng = random.Random(3)
    holes = []
    holes.append((wound(O["Engine_House"], H["stern"], 1, 121, 1.5, 9.0, 9.0, 1, (-3.2, .6, 4.4, 8.2), root, clean=False), 9.5, 1.0))
    holes.append((wound(O["Command_House"], H["head"], 1, -131.5, 8.2, 4.6, 5.0, 2, (5.6, 8.8), root), 5.0, 1.0))
    c = Vector((23.4, -7, 2))                                            # a cargo unit torn open, its load spilling
    g = bmesh.new()
    block(g, -8.4, 8.4, -12.3, 12.3, -9.9, 9.9, LIV)
    inner = bmesh.new()
    block(inner, -7.9, 7.9, -11.8, 11.8, -9.4, 9.4, INNARDS)
    unit7 = part(g, "Cargo_07", root, (14.9, -7, 0))
    unit7.rotation_euler = (rad(2), rad(-3), rad(4))
    bpy.context.view_layer.update()
    hole = jagged((8.4, 1.5, 1.0), 6.6, (.9, 1.15, 1.05), 5)
    for cut in (inner, hole):
        carve(unit7, [cut])
    collision("Collision_Cargo_07", unit7, -8.5, 8.5, -12.5, 12.5, -10, 10)
    g = bmesh.new()                                                      # corner frame and ribs, bent where the wall went
    for s in (-1, 1):
        for z in (-9.7, 9.7):
            beam(g, (s * 8.2, -12.2, z), (s * 8.2, 12.2, z), .9, .9, GREY)
        for y in (-12, 12):
            beam(g, (s * 8.2, y, -9.8), (s * 8.2, y, 9.8), .9, .9, GREY)
            beam(g, (-8.2, y, s * 9.7), (8.2, y, s * 9.7), .9, .9, GREY)
    for y in (-9, -6, 9):
        beam(g, (8.55, y, -9.4), (8.55, y, 9.4), .5, .35, LIV)
    for y in range(-9, 10, 3):
        beam(g, (-7.6, y, 10.05), (7.6, y, 10.05), .5, .35, LIV)
        beam(g, (-7.5, y, -8.9), (-7.5, y, 9), .3, .5, METAL)
    part(g, "Broken_Unit_Frame", unit7)
    g = bmesh.new()
    for i in range(60):
        s = rng.uniform(1.1, 2.0)
        box(g, T((rng.uniform(-6.3, 4.5), rng.uniform(-9, 9), -9.0 + s / 2 + rng.uniform(0, 1) ** 2 * 9)) @ R(rng.uniform(-14, 14), "Z") @ R(rng.uniform(-9, 9), "X"), (s, s * rng.uniform(.8, 1.3), s), rng.choice((METAL, TRIM, GREY, LIV)))
    for i in range(15):
        s = rng.uniform(.9, 1.6)
        box(g, T((rng.uniform(9, 22), rng.uniform(-9, 11), rng.uniform(-8, 9))) @ R(rng.uniform(0, 180), "X") @ R(rng.uniform(0, 180), "Z"), (s, s, s), rng.choice((METAL, TRIM, GREY)))
    for k in range(9):
        a = 2 * math.pi * k / 9
        torn(g, Vector((8.4, 1.5 + 7.0 * math.cos(a), 1.0 + 6.2 * math.sin(a))), Vector((1, .25 * math.cos(a), .25 * math.sin(a))).normalized(), 2.8, rng, TRIM)
    for y in (-8.5, -4.5, -.5, 3.5, 7.5):
        beam(g, (7.5, y, -8.6), (7.5, y, -3.2 - rng.uniform(0, 1.5)), .5, .5, METAL)
        beam(g, (7.5, y, 8.8), (7.5, y, 5.8 + rng.uniform(0, 1)), .5, .5, METAL)
    spill = part(g, "Spilled_Cargo", root, (14.9, -7, 0))
    holes.append((c, 5.2, .62))
    hoop = shapes.HOOPS[1]                                               # the middle coil has lost its lower port corner
    bite(O["Keel"], (25.5, hoop, -13.5), 9.0, 6)
    g = bmesh.new()
    for q, d in (((28.5, hoop, -3.6), (.1, .1, -1)), ((16.4, hoop, -17.4), (1, .1, -.1))):
        for i in range(12):
            a = 2.4 * i
            off = Vector((math.cos(a) * .8, math.sin(a) * .9, 0)) if abs(d[2]) > .5 else Vector((0, math.sin(a) * .9, math.cos(a) * .8))
            cable(g, Vector(q) + off - Vector(d) * 1.5, Vector(d) + Vector((rng.uniform(-.3, .3), rng.uniform(-.3, .3), rng.uniform(-.3, .3))), rng.uniform(1.8, 4.5), rng, .11, (METAL, DARK, TRIM, EMBER)[i % 4])
        turned(g, Vector(q) - Vector(d) * .7, Vector(q) - Vector(d) * .3, ((0, 1.1), (1, 1.1)), DARK, 14)
        hoopring(g, (0, 0, 0), .75, .75, 2, ((-.9, -.12), (-.9, .12), (.9, .12), (.9, -.12)), METAL, 14, axis_frame(Vector(q) - Vector(d) * .3, Vector(q) + Vector(d) * .9)[0])
    part(g, "Broken_Coil", root)
    holes.append((Vector((25, hoop, -10)), 6.5, .9))
    collars = [o for o in root.children_recursive if o.name.startswith("Collision_Coil")]
    for o in collars:
        mid = sum((v.co for v in o.data.vertices), Vector()) / len(o.data.vertices)
        if abs(mid.y - hoop) < 3 and mid.x > 18 and mid.z < -5:
            bpy.data.objects.remove(o)
    dark_windows([o for o in root.children_recursive], .72)
    bpy.context.view_layer.update()
    for n in ("Engine_House", "Command_House", "Cargo_07", "Keel", "Cargo_09"):
        if n == "Cargo_09":
            O[n].data = O[n].data.copy()
        refine(O[n], holes)
    for i, (c_, r, _) in enumerate(holes[:2]):
        ship.mark("Breach", c_, (1, 0, 0))
    return ship, holes, 0.0


def derelict_trader():
    ship = trader.build()
    root, hull = ship.root, ship.hull
    root.name = ship.name = "kitchen_table_derelict"
    O = bpy.data.objects
    rng = random.Random(8)
    door = O["Shop_Front"]                                               # hangs from one hinge, wide open
    gone("Drive_Glow_01", "FTL_Glow_01", "Lifeboat_01", "Emblem", "Roof_Fan", "Leg_02")
    bpy.context.view_layer.update()
    at = door.matrix_world.copy()
    for o in list(animated):
        o.animation_data_clear()
    animated.clear()
    door.matrix_world = at @ R(118, "Y") @ R(9, "Z")
    O["Leg_01"].rotation_euler = (0, rad(-64), 0)
    # the kitchen, open to the stars: the table is still there
    skin = O["Hull"]
    room = bmesh.new()
    block(room, -4.9, -.9, -5.3, .3, -.25, 2.95, INNARDS)
    carve(skin, [room, jagged(hull.side(-2.4, -1, 1.35)[0], 1.0, (1.9, 2.15, 1.35), 4, 2)])
    f = O["Fittings"]
    bite(f, hull.side(-2.4, -1, 1.35)[0], 2.35, 4)
    g = bmesh.new()
    slab(g, T((-2.7, -2.4, .49)), (.95, 1.7, .06), METAL, .02)
    for x in (-3.05, -2.35):
        for y in (-3.1, -1.7):
            rod(g, (x, y, -.25), (x, y, .47), .035, METAL, 6)
    for x, y, a, tip in ((-2.05, -2.8, 90, 0), (-2.05, -1.9, 90, 0), (-3.45, -2.1, -90, 0), (-1.5, -4.3, 40, 82)):
        m = T((x, y, -.25 + (.25 if tip else 0))) @ R(a + 180, "Z") @ R(tip, "X")
        slab(g, m @ T((0, 0, .44)), (.42, .42, .06), LIV, .02)
        slab(g, m @ T((0, .2, .74)), (.42, .05, .55), LIV, .02)
        for sx in (-.17, .17):
            for sy in (-.17, .17):
                rod(g, m @ Vector((sx, sy, 0)), m @ Vector((sx, sy, .42)), .02, METAL, 5)
    turned(g, (-2.75, -2.6, .52), (-2.75, -2.6, .62), ((0, .04), (1, .045)), LIV, 10, DARK)
    turned(g, (-2.5, -2.1, .52), (-2.5, -2.1, .56), ((0, .09), (1, .13)), GREY, 14, METAL)
    rod(g, (-2.7, -2.4, 2.95), (-2.7, -2.35, 1.9), .012, DARK, 5)
    turned(g, (-2.7, -2.35, 1.95), (-2.69, -2.33, 1.75), ((0, .05), (1, .2)), LIV, 14, OFF)
    for z in (.65, 1.3, 1.95):                                           # shelves, a stove, cupboards along the inner wall
        slab(g, T((-1.05, -2.6, z)), (.3, 3.6, .04), METAL, .01)
        for k in range(8):
            y = -4.2 + k * .42 + rng.uniform(-.1, .1)
            if rng.random() < .6:
                turned(g, (-1.08, y, z + .02), (-1.08, y, z + .2), ((0, .07), (.8, .075), (1, .04)), rng.choice((METAL, LIV, GREY)), 8)
    slab(g, T((-1.35, -.2, .2)), (.8, .8, .9), GREY, .04)
    n0 = hull.side(-2.4, -1, 1.35)[1]
    for k in range(5):                                                   # bent hull frames across the hole
        y = -4.3 + k * .95
        pts = [hull.side(y, -1, z)[0] - n0 * (.18 + rng.uniform(0, .2)) for z in np.linspace(-.3, 2.9, 6)]
        lost = rng.randrange(1, 4)
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            if i != lost:
                beam(g, a, b, .10, .16, METAL, n0)
    for k in range(9):
        a = 2 * math.pi * (k + rng.uniform(-.3, .3)) / 9
        q, qn = hull.side(-2.4 + 2.25 * math.cos(a), -1, 1.35 + 1.4 * math.sin(a))
        torn(g, q, qn, .85, rng, LIV, .04)
    for k in range(9):
        cable(g, (-4.0 + rng.uniform(-.4, .4), rng.uniform(-4.4, -.4), rng.uniform(1.8, 2.8)), Vector((-1, rng.uniform(-.6, .6), rng.uniform(-.9, .2))), rng.uniform(.8, 2.0), rng, .02)
    part(g, "Kitchen", root)
    # the ring has lost a span; its ends show coil, cooling and frame
    ry, rr = shapes.RING
    a0 = rad(148)
    gapc = Vector((rr * math.cos(a0), ry, rr * math.sin(a0)))
    bite(O["Drive"], gapc, 2.9, 9)
    g = bmesh.new()
    for s in (-1, 1):
        a = a0 + s * rad(16.5)
        c = Vector((rr * math.cos(a), ry, rr * math.sin(a)))
        d = Vector((math.sin(a), 0, -math.cos(a))) * s
        hoopring(g, (0, 0, 0), .42, .42, 2, ((-.7, -.06), (-.7, .06), (.7, .06), (.7, -.06)), TRIM, 12, axis_frame(c - d * .5, c + d * .5)[0])
        for i in range(14):
            t = 2.4 * i
            off = Vector((d.z, 0, -d.x)) * math.cos(t) * .5 + Vector((0, 1, 0)) * math.sin(t) * .8
            cable(g, c + off - d * .8, d + Vector((rng.uniform(-.4, .4), rng.uniform(-.4, .4), rng.uniform(-.4, .4))), rng.uniform(.9, 2.4), rng, .045, (METAL, DARK, TRIM)[i % 3])
        turned(g, c - d * .55, c - d * .35, ((0, .75), (1, .75)), DARK, 12)
        for k in range(4):
            off = Vector((d.z, 0, -d.x)) * (.6 if k % 2 else -.6) + Vector((0, 1.1 if k > 1 else -1.1, 0))
            beam(g, c + off - d * .9, c + off + d * rng.uniform(.2, .9), .16, .16, METAL)
    part(g, "Broken_Ring", root)
    for o in [o for o in root.children_recursive if o.name.startswith("Collision_Coil")]:
        mid = sum((v.co for v in o.data.vertices), Vector()) / len(o.data.vertices)
        if (mid - gapc).length < 3.4:
            bpy.data.objects.remove(o)
    g = bmesh.new()                                                      # stock adrift in the hold
    for i in range(13):
        s = rng.uniform(.2, .5)
        slab(g, T((rng.uniform(-.4, 5.5), rng.choice((rng.uniform(-9.2, -7.0), rng.uniform(-5.0, -2.8))), rng.uniform(-3.2, -1.2))) @ R(rng.uniform(0, 180), "X") @ R(rng.uniform(0, 180), "Z"), (s, s * 1.2, s), rng.choice((METAL, TRIM, LIV, GREY)), .03)
    part(g, "Adrift", root)
    e = O["ShopFront_01"]
    e.name = "Entry_01"
    dark_windows([o for o in root.children_recursive], 1.0)
    for ob in root.children_recursive:                                   # lamps out
        if ob.type == "MESH":
            for i, m in enumerate(ob.data.materials):
                if m and m.name in ("Light_White", "Light_Red", "Light_Green", "Radiator_Warm", "Drive_Light"):
                    ob.data.materials[i] = MATS[OFF] if m.name != "Radiator_Warm" else MATS[DARK]
    g = bmesh.new()                                                      # one distress lamp still blinks
    turned(g, (0, 0, 0), (0, 0, .16), ((0, .14), (.7, .12), (1, .04)), RED, 10)
    o = part(g, "Distress_Lamp", root, (-1.2, -13.0, 7.62))
    clip(o, "Idle", "scale", -1, ((0, .05), (1.2, .05), (1.3, 1), (1.6, 1), (1.7, .05), (4, .05)), "LINEAR")
    h = hull.side(-2.4, -1, 1.35)[0]
    holes = [(h, 2.0, .9), (gapc, 2.6, .85), (hull.side(8.5, 1, 1.5)[0], 1.6, .8)]
    bpy.context.view_layer.update()
    refine(O["Hull"], holes, 1.3)
    refine(O["Drive"], holes)
    return ship, holes, .55


def fade():
    """Years of dust: the same paint, half gone."""
    for n in ("Livery", "Livery_Trim"):
        nt = bpy.data.materials[n].node_tree
        for q in [nt.nodes["Principled BSDF"].inputs["Base Color"]] + [s for x in nt.nodes if x.type == "MIX" for s in x.inputs if s.type == "RGBA"]:
            c = Vector(q.default_value[:3])
            q.default_value = (*c.lerp(Vector((.30, .27, .23)), .42), 1)


if __name__ == "__main__":
    reset()
    MATS.extend((material("Ember", (1, .20, .03), glow=1.6), material("Innards", (.30, .25, .20), rough=.8)))
    which = "derelict" if "derelict" in OPT else "freighter"
    ship, holes, age = derelict_trader() if which == "derelict" else damaged_freighter()
    stain(ship.root.children_recursive, holes, age)
    culture = "borrowed-fortune" if which == "derelict" else "compound-interest"
    livery(culture)
    sooty()
    if which == "derelict":
        fade()
    done(ship, culture, 60000 if which == "freighter" else 35000, False)
    livery(culture)
    st = Stage()
    st.space_light()
    if which == "derelict":
        st.lamp("POINT", 420, (1, .82, .6), (-2.2, -4.2, 2.5), .3)
        st.lamp("POINT", 160, (.7, .85, 1), (3.4, -4.6, -1.0), .3)
        st.shoot("17_trader_derelict", (-34, -46, 17), (-.6, 0, .4), 42)
        st.shoot("t_kitchen", (-13, -7, 3.4), (-3, -2.4, 1.1), 42)
        st.shoot("t_entry", (19, -21, 3), (2, -5.5, -2.2), 36)
    else:
        st.lamp("POINT", 9000, (1, .85, .7), (30, -7, 6), 2)
        st.lamp("POINT", 9000, (1, .85, .7), (34, 112, 9), 2)
        st.lamp("POINT", 900, (1, .5, .2), (12, 121, 3), 1)
        st.lamp("POINT", 300, (1, .6, .3), (10, -131, 7.5), 1)
        print("AT", [round(v, 1) for v in holes[0][0]])
        st.shoot("16_freighter_damaged", (330, -215, 135), (0, 0, -4), 43)
        st.shoot("19_freighter_breach", (52, 92, 14), (12, 121, 1), 40)
        st.shoot("t_wound2", (40, -152, 18), (10, -130, 5), 42)
        st.shoot("t_cargo", (62, -36, 4), (18, -9, -2), 38)
