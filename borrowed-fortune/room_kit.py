"""Parts shared by the walkable rooms of the Loose Tide: shells, doors, desks, screens, rails and posed crew for pictures.

build_engine_room.py and build_medical_bay.py import it. Rooms have their origin on the floor, forward along -Y, +X port.
"""
from build_character import *                    # noqa: F403

kbd = random.Random(11)
UP = V((0, 0, 1))


def keys(bm, M, w, h, nx, ny, lit=.35):
    """A field of real buttons and toggles."""
    for i in range(nx):
        for j in range(ny):
            P = M @ T(-w / 2 + (i + .5) * w / nx, -h / 2 + (j + .5) * h / ny)
            r = kbd.random()
            if r < .15:
                lathe(bm, P, [(0, .011), (.010, .010), (.012, .005), (.030, .004)], [DARK, DARK, METAL], 6)
            else:
                box(bm, P @ T(0, 0, .006), (w / nx * .62, h / ny * .55, .014), kbd.choice((WARM, CYAN, MUST, CORAL)) if r < .15 + lit else METAL)


def display(bm, M, w, h, kind):
    """Framed screen with abstract shapes: no letters, no numbers."""
    cbox(bm, M, (w + .05, h + .05, .05), DARK, .012)
    if kind == "sweep":
        for r in (.42, .28, .14):
            sector(bm, M, h * r - .004, h * r + .004, 0, 2 * math.pi, .025, .028, CYAN, 20)
        bar(bm, M @ V((0, 0, .027)), M @ V((h * .3, h * .28, .027)), .006, CYAN)
    elif kind == "bars":
        n = max(5, round(w / .05))
        for i in range(n):
            t = kbd.uniform(.2, .85) * h
            box(bm, M @ T((-.45 + (i + .5) * .9 / n) * w, -h * .42 + t / 2, .027), (w * .55 / n, t, .003), CYAN if i % 3 else MUST)
    elif kind == "wave":
        n = 22
        pts = [V(((-.45 + .9 * i / n) * w, h * .30 * math.sin(i * 1.05) * (1 if 6 < i < 13 else .25), .027)) for i in range(n + 1)]
        for a, b in zip(pts, pts[1:]):
            bar(bm, M @ a, M @ b, .007, CYAN)
        box(bm, M @ T(0, -h * .40, .027), (w * .8, .008, .003), MUST)
    else:
        for i in range(5):
            box(bm, M @ T(-w * .1 + kbd.uniform(-.08, .08) * w, (-.36 + i * .18) * h, .027), (w * kbd.uniform(.35, .7), h * .05, .003), CYAN if i != 2 else CORAL)
        box(bm, M @ T(w * .38, 0, .027), (w * .1, h * .8, .003), CYAN)


def desk(bm, M, w, body, trim, screens, stand=False):
    """Control desk: the operator is on its +Y side facing -Y. stand raises it for someone on their feet."""
    h = .80 if stand else .62
    for s in (-1, 1):
        cbox(bm, M @ T(s * (w / 2 - .05), -.24, h / 2 - .03), (.07, .46, h - .06), body, .015)
    cbox(bm, M @ T(0, -.44, h / 2 + .02), (w, .10, h + .04), body, .02)
    top = M @ facing((0, -.24, h + .015), (0, .30, 1), (0, -1, .3))
    cbox(bm, top, (w, .50, .06), body, .015)
    cbox(bm, top @ T(0, -.245, .012), (w, .035, .07), trim, .012)
    for x in (-w * .30, w * .30):
        cbox(bm, top @ T(x, .02, .032), (w * .30 + .03, .30, .014), DARK, .005)
        keys(bm, top @ T(x, .02, .039), w * .30, .27, 7, 6)
    for x, m in ((-.06, CORAL), (0, MUST), (.06, TURQ)):
        box(bm, top @ T(x, .02, .035), (.018, .24, .012), DARK)
        bar(bm, top @ V((x, .02, .03)), top @ V((x, -.02, .13)), .014, METAL)
        cbox(bm, top @ T(x, -.022, .14), (.045, .035, .035), m, .010)
    for x, sw, kind in screens:
        display(bm, M @ facing((x, -.47, h + .18), (0, 1, .55)), sw, .24, kind)
        bar(bm, M @ V((x, -.46, h)), M @ V((x, -.48, h + .16)), .04, METAL)


def inside(poly, x, z):
    """True when the point lies in the counter-clockwise convex outline."""
    return all((b[0] - a[0]) * (z - a[1]) - (b[1] - a[1]) * (x - a[0]) > -1e-6 for a, b in zip(poly, poly[1:] + poly[:1]))


def shell(rt, poly, y0, y1, doors, paints, floor_paint, th=.12, tile=(1.15, .95)):
    """Room drawn as an XZ outline between y0 and y1, lined with separate plates. doors: (end, x, z) with end -1 for the
    forward wall. paints(z) picks a lining colour. Returns nothing; adds collision for every wall."""
    n = len(poly)
    cx, cz = sum(p[0] for p in poly) / n, sum(p[1] for p in poly) / n
    bm = bmesh.new()
    for i, (a, b) in enumerate(zip(poly, poly[1:] + poly[:1])):
        a, b = V((a[0], 0, a[1])), V((b[0], 0, b[1]))
        d = (b - a).normalized()
        out = V((d.z, 0, -d.x))
        pts = [p + V((0, y, 0)) + out * o for o in (0, th) for y in (y0 - th, y1 + th) for p in (a - d * (th * .4 if o else 0), b + d * (th * .4 if o else 0))]
        drop = out * (.03 if i == 0 else 0)                          # the slab lies under the deck plates, never level with them
        quadset(bm, [pts[k] + (drop if k < 4 else V()) for k in (0, 1, 3, 2, 4, 5, 7, 6)], BOXF, DARK)
        collider(f"Collision_Shell_{i + 1}", rt, pts)
        if i == 0:
            continue
        F = basis(a, d, (0, 1, 0), -out)                             # lining: X up the wall, Y along the room
        L, cols = (b - a).length, max(1, round((y1 - y0) / tile[0]))
        rows = max(1, round(L / tile[1]))
        for r in range(rows):
            for c in range(cols):
                w, h = L / rows, (y1 - y0) / cols
                z = (F @ V(((r + .5) * w, 0, 0))).z
                cbox(bm, F @ T((r + .5) * w, y0 + (c + .5) * h, .015), (w - .03, h - .03, .03), paints(z), .008)
    for i in range(max(1, round((y1 - y0) / .95))):                  # deck plates
        m = max(1, round((y1 - y0) / .95))
        h = (y1 - y0) / m
        x0, x1 = poly[0][0], poly[1][0]
        k = round((x1 - x0) / .98)
        for c in range(k):
            w = (x1 - x0) / k
            cbox(bm, T(x0 + (c + .5) * w, y0 + (i + .5) * h, -.012), (w - .018, h - .018, .024), floor_paint(), .006)
    finish(bm, "Shell", rt)
    for end, y in ((-1, y0), (1, y1)):
        bm = bmesh.new()
        lo, hi = sorted((y, y + end * th))
        vs = [[bm.verts.new((x, q, z)) for x, z in poly] for q in (lo, hi)]
        for f in (vs[0], vs[1][::-1], *[(vs[0][k], vs[0][(k + 1) % n], vs[1][(k + 1) % n], vs[1][k]) for k in range(n)]):
            bm.faces.new(f).material_index = METAL
        wall = finish(bm, "Wall_Fore" if end < 0 else "Wall_Aft", rt)
        holes = []
        for e, x, z in doors:
            if e == end:
                carve(wall, T(x, y + end * th / 2, z + .97), (.96, th * 3, 1.98), METAL)
                holes.append((T(x, y, z), (-.48, -.6, -.02), (.48, .6, 1.96)))
        colliders_around(f"Collision_{wall.name}", rt, [(x, q, z) for x, z in poly for q in (lo, hi)], holes)
        bm = bmesh.new()
        F = facing((0, y, 0), (0, -end, 0))
        s = F.to_3x3().col[0].x
        xs, zs = [p[0] for p in poly], [p[1] for p in poly]
        nx, nz = round((max(xs) - min(xs)) / tile[0]), round((max(zs) - min(zs)) / tile[1])
        w, h = (max(xs) - min(xs)) / nx, (max(zs) - min(zs)) / nz
        for i in range(nx):
            for k in range(nz):
                qx, qz = min(xs) + (i + .5) * w, min(zs) + (k + .5) * h
                corner = [(qx + a * (w / 2 - .02), qz + b * (h / 2 - .02)) for a in (-1, 1) for b in (-1, 1)]
                if not all(inside(poly, *c) for c in corner) or any(e == end and abs(qx - x) < w / 2 + .58 and qz - h / 2 < z + 2.08 and qz + h / 2 > z for e, x, z in doors):
                    continue
                cbox(bm, F @ T(qx * s, qz, .015), (w - .03, h - .03, .03), paints(qz), .008)
        finish(bm, wall.name + "_Lining", rt)


def doorway(rt, n, end, x, y, z, paint_, deep=1.3, slide=1.0):
    """Framed sliding door with a lit stub of passage behind it, and its Entry_ marker. Returns the door."""
    F = facing((x, y, z), (0, -end, 0))                              # local Z points into the room
    bm = bmesh.new()
    for s in (-1, 1):
        cbox(bm, F @ T(s * .52, 1.0, -.02), (.09, 2.04, .22), METAL, .015)
        box(bm, F @ T(s * .60, 1.03, -.12 - deep / 2), (.04, 2.10, deep), PALE)
        box(bm, F @ T(s * .57, 1.00, -.12 - deep / 2), (.03, .08, deep - .1), MUST)
    cbox(bm, F @ T(0, 2.02, -.02), (1.13, .09, .22), METAL, .015)
    box(bm, F @ T(0, 2.02, .10), (.4, .03, .02), CYAN)
    box(bm, F @ T(0, -.015, -.12 - deep / 2), (1.24, .03, deep + .2), METAL)
    box(bm, F @ T(0, 2.09, -.12 - deep / 2), (1.24, .04, deep), DARK)
    box(bm, F @ T(0, 2.06, -.12 - deep / 2), (.24, .03, deep * .7), WARM)
    cbox(bm, F @ T(0, 1.03, -.14 - deep), (1.22, 2.10, .06), TURQ, .01)
    cbox(bm, F @ T(0, 1.0, -.10 - deep), (.86, 1.86, .04), paint_, .02)
    box(bm, F @ T(0, 1.48, -.075 - deep), (.24, .24, .02), WARM)
    finish(bm, f"Door_{n:02d}_Frame", rt)
    bm = bmesh.new()
    P = F @ T(0, 0, .055)
    cbox(bm, P @ T(0, .985, 0), (.98, 1.95, .06), paint_, .015)
    for q in (.45, 1.0):
        cbox(bm, P @ T(0, q, .035), (.72, .10, .025), METAL, .008)
    box(bm, P @ T(0, 1.50, .032), (.26, .26, .02), WARM)
    bar(bm, P @ V((-.34, .86, .06)), P @ V((-.34, 1.12, .06)), .028, MUST)
    ob = finish(bm, f"Door_{n:02d}", rt, tuple(P @ V((0, .985, 0))))
    collider(f"Collision_Door_{n:02d}", ob, [P @ V(p) for p in corners((-.49, .01, -.03), (.49, 1.96, .03))])
    collider(f"Collision_Passage_{n:02d}_Floor", rt, [F @ V(p) for p in corners((-.6, -.1, -.1 - deep), (.6, 0, 0))])
    collider(f"Collision_Passage_{n:02d}_End", rt, [F @ V(p) for p in corners((-.6, 0, -.2 - deep), (.6, 2.1, -.08 - deep))])
    marker(f"Entry_{n:02d}", rt, F @ V((0, 0, .75)), (0, -end, 0), size=.4)
    h = V(ob.location)
    clip(ob, f"Door_{n:02d}_Open", "location", [(1, h), (26, h + F.to_3x3() @ V((slide, 0, 0)))])
    return ob


def railing(bm, rt, name, pts, z, h=.88):
    """Two-bar guard rail along XY points on a deck at height z, with thin collision."""
    for a, b in zip(pts, pts[1:]):
        a, b = V((*a, z)), V((*b, z))
        n = max(1, round((b - a).length / .95))
        for i in range(n + 1):
            p = a.lerp(b, i / n)
            bar(bm, p, p + UP * h, .035, METAL)
        for q, m, r in ((h, MUST, .020), (h * .52, METAL, .012)):
            tube(bm, [a + UP * q, b + UP * q], r, m, 7)
        bar(bm, a + UP * .05, b + UP * .05, .015, MUST, .10)
        d = (b - a).normalized().cross(UP) * .03
        collider(f"Collision_Rail_{name}_{len([o for o in rt.children if o.name.startswith('Collision_Rail')]) + 1}", rt, [p + s * d + UP * q for p in (a, b) for s in (-1, 1) for q in (0, h)])


def cast(arm, M, turns, move=(0, 0, 0)):
    """Frozen copy of a rigged person for a picture. Remove the returned object when done."""
    pose(arm, turns, None, move)
    arm.matrix_world = M
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    parts = []
    for o in arm.children_recursive:
        if o.type == "MESH":
            c = link(bpy.data.objects.new("cast", bpy.data.meshes.new_from_object(o.evaluated_get(dg))), None)
            c.matrix_world = o.matrix_world.copy()
            o.hide_render = True
            parts.append(c)
    with bpy.context.temp_override(active_object=parts[0], selected_editable_objects=parts):
        bpy.ops.object.join()
    return parts[0]


WORK = {**stand(0, 0), **pair(upper_arm=[(Y, 33), (X, -28)], forearm=[(TWIST, 20), (ELBOW, 52)], fingers=[(Y, 34)], fingertips=[(Y, 34)])}
