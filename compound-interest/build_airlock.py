"""Builds the room behind each of Compound Interest's crew locks: suits, bench, controls, status lamps, corridor.

Run through the fleet queue:  run_blender.py build_airlock.py [--draft] [--only 28_airlock_inside,...]
Origin: the outer sill, -Y outward. Put it at any Airlock_nn marker of the ship and hide that lock's AirlockBlank_nn.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_ship import *  # noqa: E402,F403
from build_ship import MATS  # noqa: E402
import build_eva_suit as eva  # noqa: E402
import ombrey  # noqa: E402

Y0, Y1, W, H = 2.0, 6.1, 1.95, 2.72                  # room: passage end, inner door wall, half width, height
END = 10.4                                           # far end of the corridor


def stored_suit(name, M, parent):
    """An empty suit from the spacewalk model, thinned out and frozen on its rack."""
    arm, pieces, socks, clips, _ = eva.make(head=False)
    turns = ombrey.stand(0, 0)
    ombrey.set_pose(arm, turns)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    swap = {"Suit weave": BURG, "Suit shell": CREAM, "Joint rubber": SHADE, "Visor": GLASS, "Suit light": SHADE}
    for ob in pieces:
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        n = len(bm.faces)
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        names = [m.name.split(".")[0] for m in ob.data.materials]
        for f in bm.faces[n:]:
            nm = names[f.material_index]
            f.material_index = swap.get(nm, BRASS)
        ev.to_mesh_clear()
    for o in [*pieces, *socks, arm]:
        bpy.data.objects.remove(o)
    me = bpy.data.meshes.new("tmp")
    bm.to_mesh(me)
    bm.free()
    for m in MATS:
        me.materials.append(m)
    ob = place("tmp", me, None, (0, 0, 0))
    mod = ob.modifiers.new("Thin", "DECIMATE")
    mod.ratio = 7500 / max(sum(len(p.vertices) - 2 for p in me.polygons), 1)
    bpy.context.view_layer.update()
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    bm = bmesh.new()
    bm.from_mesh(ev.data)
    bpy.data.objects.remove(ob)
    out = finish(bm, name, parent, normals=False)
    out.matrix_basis = M
    return out


def wall_ring(bm, w, h, c, y0, y1, mat, t=.18):
    """Pressure frame: an octagonal ring standing in the room's section."""
    a, b = chamfered(w, h / 2, c), chamfered(w - t, h / 2 - t, c * .8)
    b = [(x, z if z > t * 1.01 - h / 2 else .02 - h / 2) for x, z in b]          # flush with the floor, nothing to trip on
    M = T(0, 0, h / 2)
    vs = [[bm.verts.new(M @ Vector((x, y, z))) for x, z in p] for y, p in ((y0, a), (y1, a), (y1, b), (y0, b))]
    for p, q in zip(vs, vs[1:] + vs[:1]):
        for i in range(8):
            bm.faces.new((p[i], p[(i + 1) % 8], q[(i + 1) % 8], q[i])).material_index = mat


def door_wall(bm, y, t, w, h, dw, dh, mat, face):
    """Bulkhead with an octagonal opening, filled by quads so nothing crosses the doorway."""
    M = T(0, 0, 0)
    a, b = [(x, z + h / 2) for x, z in chamfered(w, h / 2, .02)], [(x, z + dh / 2) for x, z in chamfered(dw, dh / 2, .2)]
    vs = [[bm.verts.new(M @ Vector((x, yy, z))) for x, z in p] for yy, p in ((y, a), (y + t, a), (y + t, b), (y, b))]
    for j, (p, q) in enumerate(zip(vs, vs[1:] + vs[:1])):
        for i in range(8):
            bm.faces.new((p[i], p[(i + 1) % 8], q[(i + 1) % 8], q[i])).material_index = (mat, face, BRASS, face)[j]


def main():
    scene = setup()
    root = empty("CompoundInterest_AirlockRoom", None, 1)
    bm = bmesh.new()
    # floor: steel tray with raised brass treads that magnetic soles and wet boots can grip
    box(bm, I, (0, (Y0 + Y1) / 2, -.06), (2 * W + .3, Y1 - Y0 + .4, .12), STEEL)
    for i in range(24):
        box(bm, I, (0, Y0 + .14 + i * .165, .012), (1.9 if i % 6 else 2.9, .055, .026), BRASS if i % 6 == 0 else SHADE)
    for s in (-1, 1):                                # glowing edge strips lead to both doors
        box(bm, I, (s * 1.03, (Y0 + Y1) / 2, .012), (.05, Y1 - Y0 - .1, .02), GOLD)
        for i in range(9):
            box(bm, I, (s * 1.45, Y0 + .3 + i * .44, .008), (.62, .07, .018), SHADE)
    box(bm, I, (0, (Y0 + Y1) / 2, H + .06), (2 * W + .3, Y1 - Y0 + .4, .12), STEEL)
    for x in (-.85, .85):                            # ceiling lights and overhead rails
        box(bm, I, (x, (Y0 + Y1) / 2, H - .04), (.34, 3.3, .07), LIGHT)
        box(bm, I, (x, (Y0 + Y1) / 2, H - .02), (.48, 3.5, .05), BRASS)
    beam(bm, I, (0, Y0 + .35, H - .24), (0, Y1 - .35, H - .24), .042, BRASS)
    for y in (Y0 + .4, 4.05, Y1 - .4):
        beam(bm, I, (0, y, H), (0, y, H - .24), .04, BRASS)
    for y in (Y0 + .08, 4.05, Y1 - .10):
        wall_ring(bm, W + .02, H, .42, y - .07, y + .07, CREAM)
    door_wall(bm, Y0 - .06, .10, W + .1, H, .70, 2.4, STEEL, BURG)
    door_wall(bm, Y1 - .02, .24, W + .1, H, .62, 2.2, CREAM, BURG)
    box(bm, I, (-W - .10, (Y0 + Y1) / 2, H / 2), (.10, Y1 - Y0 + .3, H + .1), STEEL)               # outer liners behind the fittings
    box(bm, I, (W + 1.06, (Y0 + Y1) / 2, H / 2), (.10, Y1 - Y0 + .3, H + .1), STEEL)
    for y in (Y0, Y1 + .1):
        box(bm, I, (W + .55, y, H / 2), (1.1, .12, H + .1), BURG)
    for z in (-.06, H + .06):
        box(bm, I, (W + .55, (Y0 + Y1) / 2, z), (1.1, Y1 - Y0 + .3, .12), STEEL)
    # port side (+X): two suit alcoves
    for y in (3.07, 5.03):
        A = T(W, y, 0) @ R(-90, "Z")                 # local -y looks into the room, +y is the alcove
        for x in (-.86, .86):
            box(bm, A, (x, .46, H / 2), (.18, .98, H), BURG)
            box(bm, A, (x, -.04, H / 2), (.10, .05, H - .3), BRASS)
        box(bm, A, (0, .98, H / 2), (1.7, .06, H), SHADE)
        for i in range(6):
            box(bm, A, (0, .94, .4 + i * .38), (1.4, .05, .06), STEEL)
        box(bm, A, (0, .46, H - .16), (1.6, .98, .32), CREAM)
        box(bm, A, (0, .30, H - .34), (1.1, .34, .05), LIGHT)
        box(bm, A, (0, .46, .03), (1.55, .95, .06), STEEL)
        for s in (-1, 1):                            # boot cups, shoulder yoke, air hose
            box(bm, A, (s * .12, .42, .07), (.19, .44, .05), BRASS)
            beam(bm, A, (s * .52, .95, 1.48), (s * .36, .55, 1.50), .05, BRASS)
            box(bm, A, (s * .70, .80, 1.1), (.05, .2, .5), CREAM)
        for a, b in zip([(.62, .9, 1.9), (.60, .72, 1.6), (.50, .74, 1.25), (.30, .84, 1.15)], [(.60, .72, 1.6), (.50, .74, 1.25), (.30, .84, 1.15), (.12, .86, 1.25)]):
            beam(bm, A, a, b, .035, SHADE)
        box(bm, A, (-.62, -.01, 1.35), (.12, .05, .26), SHADE)
        box(bm, A, (-.62, -.04, 1.42), (.07, .02, .05), GREEN)
    for y in (4.05,):
        prism(bm, T(W - .02, y, 1.36) @ R(90, "Z"), chamfered(.17, 1.30, .04), -.02, .10, CREAM)
    # starboard side (-X): bench, tool wall, tethers, air bottles
    B = T(-W, 0, 0) @ R(90, "Z")                     # local -y looks into the room, x runs along +y
    for x0, x1, m in ((2.10, 3.98, BURG), (4.12, 6.02, BURG)):
        prism(bm, B @ T((x0 + x1) / 2, 0, 1.62), chamfered((x1 - x0) / 2, .90, .08), -.03, .12, m)
        prism(bm, B @ T((x0 + x1) / 2, 0, .34), chamfered((x1 - x0) / 2, .30, .06), -.03, .12, CREAM)
    prism(bm, B @ T(3.25, 0, .45), chamfered(1.05, .05, .02), -.52, .02, BRASS)
    prism(bm, B @ T(3.25, 0, .51), chamfered(1.02, .035, .02), -.50, .0, SHADE)
    for x in (2.40, 3.25, 4.10):
        beam(bm, B, (x, -.42, .42), (x, 0, .10), .06, BRASS)
    for x in (2.55, 3.25, 3.95):                     # bench straps for boots-off waits
        box(bm, B, (x, -.24, .55), (.06, .50, .012), CREAM)
    beam(bm, B, (2.25, -.12, 1.02), (4.25, -.12, 1.02), .045, BRASS)
    for x in (2.3, 3.25, 4.2):
        beam(bm, B, (x, 0, 1.02), (x, -.12, 1.02), .04, BRASS)
    for x in (2.75, 3.65):                           # tether reels
        lathe(bm, [(.20, 0), (.20, .03), (.13, .04), (.13, .12), (.20, .13), (.20, .16)], [BRASS, BRASS, CREAM, BRASS, BRASS], 16, B @ T(x, -.03, 1.78) @ R(90, "X"))
        beam(bm, B, (x + .13, -.12, 1.75), (x + .13, -.12, 1.34), .02, CREAM)
        box(bm, B, (x + .13, -.12, 1.30), (.06, .04, .10), BRASS)
    for i in range(3):                               # spare air
        lathe(bm, [(.03, 0), (.085, .06), (.085, .62), (.03, .70)], [BRASS, CREAM if i % 2 else BURG, BRASS], 12, B @ T(4.75 + i * .24, -.14, .72))
        for z in (.90, 1.24):
            box(bm, B, (4.75 + i * .24, -.08, z), (.22, .20, .04), STEEL)
    box(bm, B, (5.0, -.10, .66), (.8, .24, .06), BRASS)
    box(bm, B, (5.0, -.05, 1.86), (.92, .10, .44), SHADE)                       # tool board
    for i in range(4):
        beam(bm, B, (4.66 + i * .22, -.12, 2.02), (4.66 + i * .22, -.12, 1.74 + .05 * (i % 2)), .035, (BRASS, CREAM, STEEL, BRASS)[i])
    # pressure controls beside both doors, reachable from floor or while floating
    for y, d in ((Y0 + .12, 1), (Y1 - .10, -1)):
        P = T(1.16, y, 1.32) @ R(0 if d < 0 else 180, "Z")
        box(bm, P, (0, 0, 0), (.42, .12, .58), SHADE)
        prism(bm, P @ R(180, "Z") @ T(0, 0, .14), disc(.12, 16), .05, .075, CREAM)
        beam(bm, P, (0, -.08, .14), (.06, -.08, .20), .02, RED)
        for i in range(3):
            box(bm, P, (-.12 + i * .12, -.07, -.08), (.075, .03, .05), (GREEN, GOLD, RED)[i])
        beam(bm, P, (-.12, -.06, -.20), (.12, -.13, -.20), .05, BRASS)          # manual equalizing lever
        box(bm, P, (.14, -.13, -.20), (.10, .05, .07), RED)
        for x in (-1.0, 1.0):
            handrail(bm, T(0, y, 0) @ (I if d > 0 else R(180, "Z")), x * .84, .02, .85, 1.95, .10)
    # corridor: ribbed octagonal run with doors either side and a pressure door at the end
    box(bm, I, (0, (Y1 + END) / 2 + .1, -.06), (2.4, END - Y1, .12), STEEL)
    box(bm, I, (0, (Y1 + END) / 2 + .1, .008), (1.5, END - Y1 - .3, .02), BURG)
    box(bm, I, (0, (Y1 + END) / 2 + .1, H - .24), (2.4, END - Y1, .12), CREAM)
    for s in (-1, 1):
        box(bm, I, (s * 1.25, (Y1 + END) / 2 + .1, H / 2), (.12, END - Y1, H), CREAM)
        box(bm, I, (s * .78, (Y1 + END) / 2 + .1, .012), (.04, END - Y1 - .3, .03), BRASS)
        box(bm, I, (s * .95, (Y1 + END) / 2 + .1, H - .34), (.12, END - Y1 - .5, .06), LIGHT)
        beam(bm, I, (s * 1.12, Y1 + .5, 1.02), (s * 1.12, END - .2, 1.02), .045, BRASS)
        for i in range(4):
            y = Y1 + .72 + i * 1.02
            plate(bm, R(-90 * s, "Z"), *sorted((-s * (y - .44), -s * (y + .44))), .18, .88, -1.19, -.04, BURG, .04)
            plate(bm, R(-90 * s, "Z"), *sorted((-s * (y - .44), -s * (y + .44))), 1.16, 2.20, -1.19, -.04, BURG if i % 2 else CREAM, .04)
            beam(bm, I, (s * 1.19, y - .51, 0), (s * 1.19, y - .51, H - .3), .09, BRASS)
            beam(bm, I, (s * 1.19, y - .51, H - .55), (s * .85, y - .51, H - .3), .09, BRASS)
    door_wall(bm, END - .02, .16, 1.3, H, .62, 2.2, CREAM, STEEL)
    for s in (-1, 1):
        prism(bm, T(s * .31, END + .12, 1.10), chamfered(.31, 1.10, .04), 0, .06, BURG)
        box(bm, I, (s * .06, END + .09, 1.05), (.04, .05, .4), BRASS)
    box(bm, I, (0, END - .05, 2.32), (.5, .05, .08), LIGHT)
    finish(bm, "LockRoom", root)

    bm = bmesh.new()                                 # one pair of lamps over each door, seen from inside the room
    for name, M in (("Outer", T(0, Y0 + .04, 2.50)), ("Inner", T(0, Y1 - .02, 2.50) @ R(180, "Z"))):
        lock_lamps(f"Airlock_{name}_Light", M @ R(90, "Y"), root, bm, "Safe" if name == "Inner" else "Unsafe")          # at pressure: the inner door may open
    finish(bm, "LampHousings", root)
    for i, y in enumerate((3.07, 5.03)):
        stored_suit(f"StoredSuit_{i + 1}", T(W + .42, y, .095) @ R(-90, "Z"), root)
    bm = bmesh.new()                                 # inner door: slides aside inside the bulkhead
    prism(bm, T(0, 0, 1.10), chamfered(.66, 1.13, .2), Y1 + .06, Y1 + .14, BURG)
    prism(bm, T(0, 0, 1.50), chamfered(.24, .30, .08), Y1 + .045, Y1 + .155, BRASS)
    prism(bm, T(0, 0, 1.50), chamfered(.18, .24, .06), Y1 + .035, Y1 + .165, LIGHT)
    for z in (.45, .85, 1.95):
        box(bm, I, (0, Y1 + .10, z), (1.10, .11, .07), CREAM)
    door = finish(bm, "InnerDoor", root, (0, Y1 + .10, 1.1))
    hull("Collision_InnerDoor", door, corners(-.66, .66, -.06, .06, -1.1, 1.13))
    for name, c in (("Floor", corners(-W, W, Y0, Y1 + .2, -.12, 0)), ("Ceiling", corners(-W, W, Y0, Y1 + .2, H, H + .12)), ("Bench", corners(-W, -W + .52, 2.2, 4.3, .1, .56)),
                    ("WallStbd", corners(-W - .1, -W + .12, Y0, Y1, 0, H)), ("Suit_1", corners(W, W + 1, 2.2, 3.95, 0, H)), ("Suit_2", corners(W, W + 1, 4.15, 5.9, 0, H)),
                    ("OuterWallA", corners(.70, W, Y0 - .06, Y0 + .06, 0, H)), ("OuterWallB", corners(-W, -.70, Y0 - .06, Y0 + .06, 0, H)), ("OuterHead", corners(-.7, .7, Y0 - .06, Y0 + .06, 2.4, H)),
                    ("InnerWallA", corners(.62, W, Y1 - .02, Y1 + .22, 0, H)), ("InnerWallB", corners(-W, -.62, Y1 - .02, Y1 + .22, 0, H)), ("InnerHead", corners(-.62, .62, Y1 - .02, Y1 + .22, 2.2, H)),
                    ("CorridorFloor", corners(-1.2, 1.2, Y1 + .2, END, -.12, .02)), ("CorridorA", corners(1.15, 1.3, Y1 + .2, END, 0, H)), ("CorridorB", corners(-1.3, -1.15, Y1 + .2, END, 0, H)),
                    ("CorridorCeiling", corners(-1.2, 1.2, Y1 + .2, END, H - .3, H)), ("CorridorEnd", corners(-1.2, 1.2, END, END + .2, 0, H))):
        hull(f"Collision_{name}", root, c)
    hull("Trigger_Lock", root, corners(-1.5, 1.5, Y0 + .1, Y1 - .1, 0, 2.6))
    for n, y in ((1, 3.2), (2, 4.9)):
        empty(f"Stand_{n:02d}", root, .4, (-.1, y, .03), forward=(0, -1, 0))
    group = [root, *root.children_recursive]
    unwrap([o for o in group if not o.name.startswith("StoredSuit")])
    scene.frame_start, scene.frame_end = 1, 45
    for n in range(1, 6):                            # the same motion under the name each lock expects
        move_clip(f"Airlock_{n:02d}_Inner_Open", door, [(1, (0, 0, 0), None), (45, (-1.30, 0, 0), None)])
    export("airlock_room.glb", group)
    print("BUILD OK triangles", count(group), "materials", len({m.name for o in solids(group) for m in o.data.materials}))
    parts = solids(group)
    for f in (1, 15, 30, 45):
        pose(group, Airlock_01_Inner_Open=f)
        trees = {o.name: tree(o) for o in parts}
        print("CHECK inner door", f, [n for n, t in trees.items() if n != "InnerDoor" and trees["InnerDoor"].overlap(t)] or "clear")
    if CHECK:                                        # in the ship: does the room stay inside the hull and clear of the bay?
        bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "compound_interest.glb"))
        ship = {o.name: o for o in bpy.context.selected_objects if o.type == "MESH" and not o.name.startswith(("Collision_", "Trigger_", "AirlockBlank", "AirlockDoor", "Icosphere"))}
        trees = {n: tree(o) for n, o in ship.items()}
        for n in range(1, 6):
            mark = next(o for o in bpy.data.objects if o.name.startswith(f"Airlock_{n:02d}") and o.type == "EMPTY")
            root.matrix_world = mark.matrix_world
            bpy.context.view_layer.update()
            print("CHECK room at lock", n, {k: len(h) for o in parts for k, t in trees.items() if (h := t.overlap(tree(o)))} or "touches nothing")
        root.matrix_world = I
        for o in list(bpy.data.objects):
            if o not in group:
                bpy.data.objects.remove(o)
        return

    # ---- presentation: two suited crew, outer passage and door for context
    studio(.4)
    for y in (3.0, 4.6):
        lamp("AREA", (0, y, H - .32), 60, size=1.6, size_y=.8)
    lamp("AREA", (0, 8.4, H - .45), 45, size=1.2, size_y=2.4)
    lamp("POINT", (-.3, Y0 + .5, 1.9), 10, color=(1, .85, .65), size=.4)
    if not DRAFT:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "airlock_room.blend"))
    people = []
    for loc, turn, turns in (((.28, 4.75, .03), 150, {}), ((-.62, 3.95, .03), 60, {"upper_arm_R": [(ombrey.Y, -10), (ombrey.X, -45)], "forearm_R": [(ombrey.X, -55)]})):
        arm, pieces, *_ = eva.make()
        arm.location, arm.rotation_euler = loc, (0, 0, math.radians(turn))
        q = ombrey.stand(0, 0)
        q.update(turns)
        ombrey.set_pose(arm, q)
        people.append((arm, pieces))
    for name, loc, target, lens, f, crowd in (("28_airlock_inside", (-.55, Y0 + .16, 1.92), (.55, Y1, 1.06), 17, 45, True), ("draft_airlock_back", (.4, Y1 - .15, 1.9), (-.5, Y0, 1.0), 17, 1, False),
                                              ("draft_airlock_corridor", (.2, 5.0, 1.7), (0, END, 1.2), 24, 45, False)):
        if ONLY and name not in ONLY or not ONLY and name.startswith("draft"):
            continue
        for _, pieces in people:
            for o in pieces:
                o.hide_render = not crowd
        pose(group, Airlock_01_Inner_Open=f)
        aim(loc, target, lens)
        shoot(name)


if __name__ == "__main__":
    main()
