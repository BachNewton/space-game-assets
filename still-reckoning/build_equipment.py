"""Three hand-held tools of the Quiet Order, sized for Oshene hands.

    The Two Halves     a pair of plain parrying batons that lock end to end into one staff
    The Plumbline      a slender rail emitter braced along the forearm; one careful shot at a time
    The Proving Slate  a thin measuring slate with a sliding bar and a row of probe pins

Run: python ../tools/run_blender.py build_equipment.py [draft] [none | render names]
Writes one .glb per item, renders/19_equipment.png and renders/20_equipment_held.png.
Forward is -Y, up is +Z, origin at the main grip. Grip_Main carries the hand's own axes: put it exactly on the
character's Hand_R (or Grip_Off on Hand_L) and the item sits in the hand.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_character as crew
import build_ship as kit
from build_ship import CHAR, COMP, DRIVE, GLASS, GOLD, HULL, box, empty, finish, lathe, tube

ALONG_FIST = Matrix.Rotation(math.radians(90), 4, "X")         # puts the hand's thumb axis along the item's -Y


def item(name):
    top = empty(name, None, .1)
    top["purpose"] = name
    return top


def marker(name, parent, at, m=None):
    ob = empty(name, parent, .03)
    ob.matrix_local = Matrix.Translation(at) @ (m or Matrix())
    return ob


def baton(bm, s):
    """One half, running along s * Y from its joint end at y = .125; grip centered on y = .125 - s * .125."""
    def y(t):
        return .125 + s * t

    w, h = .0125, .0165
    rings = []
    for t, k in ((.0, .82), (.006, 1), (.045, 1), (.050, .90), (.200, .90), (.205, 1.12), (.222, 1.12), (.227, 1), (.500, .86), (.512, .70)):
        a, b, c = w * k, h * k, .0045 * k
        rings.append([Vector((x, y(t), z)) for x, z in ((a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c), (-a + c, -b), (a - c, -b))])
    kit.ring_loft(bm, rings, [GOLD, HULL, HULL, CHAR, GOLD, GOLD, HULL, HULL, GOLD])
    for i in range(9):                     # wrapped grip, below the ends of the shell
        t = .060 + i * .0155
        a, b = w * .97, h * .97
        box(bm, (-a, y(t), -b), (a, y(t + .010), b), CHAR)
    box(bm, (-.0022, y(.245), .8 * h), (.0022, y(.485), h + .0004), DRIVE)                   # charge line, lit when it is live
    box(bm, (w * .7, y(.232), -.006), (w + .0016, y(.262), .006), CHAR)                      # cell door and its catch
    tube(bm, (w, y(.256), 0), (w + .0026, y(.256), 0), .0028, .0028, GOLD, None, 10)
    box(bm, (-w - .0018, y(.208), -.005), (-w * .7, y(.219), .005), CHAR)                    # safety slide in the guard


def two_halves():
    top = item("TwoHalves")
    bm = bmesh.new()
    baton(bm, -1)
    lathe(bm, (0, .120, 0), (0, .165, 0), [(0, .0062, GOLD), (.040, .0056, GOLD), (.045, .004, GOLD)], None, 16)        # locking stud
    finish(bm, "Half_A", top, bevel=.0007, smooth_shade=True)
    bm = bmesh.new()
    baton(bm, 1)
    b = finish(bm, "Half_B", top, (0, .125, 0), bevel=.0007, smooth_shade=True)
    kit.solid("Collision_Half_A", top, (-.014, -.387, -.019), (.014, .125, .019))
    kit.solid("Collision_Half_B", b, (-.014, 0, -.019), (.014, .512, .019))
    marker("Grip_Main", top, (0, 0, 0), ALONG_FIST)
    marker("Grip_Off", b, (0, .125, 0), ALONG_FIST)
    marker("Tip", top, (0, -.387, 0))
    marker("Holster", top, (.02, -.12, 0))
    home = b.location.copy()               # stowed the halves lie side by side; the clip slides one back and locks it on
    kit.clip(b, "Halves_Join", 41, lambda f: {"location": home + Vector((.034 * (1 - kit.smooth(24, 33, f)), -.500 + .555 * kit.smooth(1, 24, f) - .055 * kit.smooth(32, 41, f), 0))}, 1)
    return top


def plumbline():
    top = item("Plumbline")
    bm = bmesh.new()
    # stock and receiver: one long tapered bar above the hand, running back along the forearm
    rows = []
    for y, w, lo, hi in ((.335, .010, .060, .082), (.330, .014, .056, .088), (.18, .016, .055, .096), (.03, .018, .052, .104), (-.10, .018, .052, .104),
                         (-.20, .016, .056, .098), (-.235, .014, .060, .094)):
        c = .006
        rows.append([Vector((x, y, z)) for x, z in ((w, lo + c), (w, hi - c), (w - c, hi), (-w + c, hi), (-w, hi - c), (-w, lo + c), (-w + c, lo), (w - c, lo))])
    kit.ring_loft(bm, rows, [GOLD, COMP, COMP, COMP, COMP, HULL])
    for s in (-1, 1):                      # the two rails, with one line of light between them
        beam_rows = [[Vector((s * x, y, z)) for x, z in ((.0045, lo), (.0125, lo + .003), (.0125, hi - .003), (.0045, hi))]
                     for y, lo, hi in ((-.225, .062, .092), (-.60, .066, .088), (-.665, .069, .085))]
        kit.ring_loft(bm, beam_rows, [HULL, GOLD])
        for i in range(5):
            y = -.27 - i * .072
            box(bm, (s * .0115, y - .006, .064), (s * .0150, y + .006, .090), GOLD)
    box(bm, (-.0018, -.650, .0755), (.0018, -.225, .0785), DRIVE)
    for y in (-.30, -.45, -.60):           # ceramic spacers
        box(bm, (-.0055, y - .008, .068), (.0055, y + .008, .074), CHAR)
    # grip: a plain oval post for a long hand, thumb stud under a guard on top of it
    kit.ring_loft(bm, [[Vector((-.004 + .0135 * math.cos(a), .004 + .0185 * math.sin(a), z)) for a in (math.tau * k / 20 for k in range(20))] for z in (-.062, -.058, -.02, .02, .056)],
                  [GOLD, CHAR, CHAR, CHAR])
    for i in range(6):
        z = -.050 + i * .0165
        kit.ring_loft(bm, [[Vector((-.004 + .0145 * math.cos(a), .004 + .0195 * math.sin(a), zz)) for a in (math.tau * k / 20 for k in range(20))] for zz in (z, z + .007)], [CHAR])
    box(bm, (-.024, -.020, .070), (-.017, .012, .086), CHAR)
    tube(bm, (-.022, -.004, .078), (-.028, -.004, .078), .0055, .0050, GOLD, None, 14)
    # forearm brace: open cuff above the sleeve, two straps
    for y in (.13, .27):
        arc = [math.radians(a) for a in range(20, 161, 14)]
        kit.ring_loft(bm, [[Vector((-.034 + r * math.cos(a), yy, .006 + r * math.sin(a))) for r, yy in ((.047, y - .022), (.053, y - .022), (.053, y + .022), (.047, y + .022))] for a in arc],
                      [CHAR] * (len(arc) - 1))
        box(bm, (-.016, y - .010, .046), (.008, y + .010, .060), HULL)
    # sight: a small lens in a hood, and a charge scale
    box(bm, (-.004, -.075, .102), (.004, -.035, .116), COMP)
    lathe(bm, (0, -.085, .128), (0, -.020, .128), [(0, .0125, HULL), (.004, .0140, HULL), (.060, .0130, GOLD), (.065, .0115, CHAR), (.061, .0100, GLASS), (.060, .002, GLASS)], None, 20)
    for i in range(7):
        box(bm, (.0172, -.085 + i * .013, .082), (.0186, -.081 + i * .013, .096), DRIVE if i < 6 else CHAR)
    # hand rest ahead of the cell
    kit.ring_loft(bm, [[Vector((w * math.cos(a), y, .050 + .010 * math.sin(a))) for a in (math.tau * k / 16 for k in range(16))]
                       for y, w in ((-.170, .010), (-.175, .015), (-.255, .015), (-.262, .010))], [GOLD, CHAR, GOLD])
    box(bm, (-.008, -.245, .054), (.008, -.185, .066), COMP)
    finish(bm, "Plumbline_Body", top, bevel=.0008, smooth_shade=True)
    bm = bmesh.new()                       # power cell, drawn out downward
    box(bm, (-.0135, -.158, .012), (.0135, -.092, .056), HULL)
    box(bm, (-.0145, -.160, .004), (.0145, -.090, .014), GOLD)
    box(bm, (-.0145, -.128, .020), (.0145, -.122, .044), DRIVE)
    cell = finish(bm, "Plumbline_Cell", top, (0, -.125, .034), bevel=.0015)
    kit.solid("Collision_Plumbline", top, (-.020, -.665, .050), (.020, .335, .142))
    kit.solid("Collision_Plumbline_Grip", top, (-.020, -.018, -.062), (.012, .026, .050))
    marker("Grip_Main", top, (0, 0, 0))
    marker("Grip_Off", top, (0, -.222, .040), Matrix(((0, 1, 0), (0, 0, -1), (-1, 0, 0))).to_4x4())      # palm up under the fore-end, thumb forward
    marker("Muzzle", top, (0, -.670, .077))
    marker("Holster", top, (0, .10, .075))
    r = cell.location.copy()
    kit.clip(cell, "Cell_Eject", 31, lambda f: {"location": r + Vector((0, 0, -.075 * kit.smooth(1, 31, f)))}, 1)
    return top


def proving_slate():
    """Lies on the open palm: the face looks along +X, the thumb closes over the top edge."""
    top = item("ProvingSlate")
    x0, x1, z0, z1, y0, y1 = -.0185, -.0065, -.118, .016, -.205, .030
    bm = bmesh.new()
    c = .008
    outline = [(y0 + c, z0), (y1 - c, z0), (y1, z0 + c), (y1, z1 - c), (y1 - c, z1), (y0 + c, z1), (y0, z1 - c), (y0, z0 + c)]
    my, mz = (y0 + y1) / 2, (z0 + z1) / 2
    kit.ring_loft(bm, [[Vector((x, my + (y - my) * k, mz + (z - mz) * k)) for y, z in outline]
                       for x, k in ((x0, .975), (x0 + .002, 1), (x1 - .002, 1), (x1, .975))], [COMP, GOLD, HULL])
    box(bm, (x1 - .001, y0 + .040, z0 + .014), (x1 + .0006, y1 - .034, z1 - .014), GLASS)     # display behind armored glass
    for i in range(23):                    # engraved scale on both long sides
        y = y0 + .046 + i * .0070
        long = .008 if i % 5 == 0 else .0045
        for z, s in ((z0 + .003, 1), (z1 - .003, -1)):
            box(bm, (x1 - .001, y - .0006, z), (x1 + .0005, y + .0006, z + s * long), CHAR)
    for k, (a, b) in enumerate(((.15, .8), (.3, .62), (.45, .7), (.6, .35), (.75, .5))):     # five plain result lines
        z = z0 + .02 + (z1 - z0 - .04) * a
        box(bm, (x1, y0 + .055, z - .0009), (x1 + .0009, y0 + .055 + .13 * b, z + .0009), DRIVE)
    for z in (z0 + .010, z1 - .010):       # guide rails for the bar
        box(bm, (x1 - .001, y0 + .036, z - .0012), (x1 + .0022, y1 - .030, z + .0012), GOLD)
    for y in (y0 + .02, y1 - .012):
        for z in (z0 + .012, z1 - .012):
            tube(bm, (x1 - .001, y, z), (x1 + .0009, y, z), .0028, .0026, GOLD, None, 10)
    box(bm, (x0 - .0012, y1 - .060, z0 + .030), (x0 + .001, y1 - .016, z0 + .080), CHAR)     # cell door on the back
    box(bm, (x0 - .001, y0 + .004, z0 + .014), (x1 - .001, y0 - .012, z1 - .014), COMP)      # pin housing
    finish(bm, "Slate_Body", top, bevel=.0005, smooth_shade=True)
    bm = bmesh.new()
    box(bm, (x1 + .0024, -.004, z0 + .002), (x1 + .0064, .004, z1 - .002), GOLD)
    box(bm, (x1 + .0060, -.0008, z0 + .02), (x1 + .0072, .0008, z1 - .02), DRIVE)
    box(bm, (x1 + .0024, -.008, z0 - .004), (x1 + .0080, .008, z0 + .008), CHAR)
    bar = finish(bm, "Slate_Bar", top, bevel=.0006)
    bar.location = (0, y1 - .040, 0)
    bm = bmesh.new()
    xm = (x0 + x1) / 2
    for i in range(7):
        z = z0 + .026 + i * (z1 - z0 - .052) / 6
        n = .018 + .006 * (1 - abs(i - 3) / 3)
        tube(bm, (xm, y0 + .010, z), (xm, y0 - .010 - n, z), .0021, .0019, HULL, None, 10)
        tube(bm, (xm, y0 - .010 - n, z), (xm, y0 - .016 - n, z), .0019, .0006, GOLD, None, 10)
    pins = finish(bm, "Slate_Pins", top, smooth_shade=True)
    pins.location = (0, .026, 0)
    kit.solid("Collision_ProvingSlate", top, (x0, y0 - .012, z0), (x1 + .006, y1, z1))
    marker("Grip_Main", top, (0, 0, 0))
    marker("Sensor", top, (xm, y0 - .040, (z0 + z1) / 2))
    marker("Holster", top, (xm, (y0 + y1) / 2, (z0 + z1) / 2))
    a = bar.location.copy()
    kit.clip(bar, "Sensor_Open", 46, lambda f: {"location": a + Vector((0, -.135 * kit.smooth(8, 46, f), 0))}, 1)
    kit.clip(pins, "Sensor_Open", 46, lambda f: {"location": (0, .026 * (1 - kit.smooth(1, 20, f)), 0)}, 1)
    return top


def hold(rig, frame, top, hand="R"):
    """Puts an item's Grip_Main exactly on the character's hand marker."""
    bpy.context.view_layer.update()
    grip = next(o for o in top.children if o.name.startswith("Grip_Main"))
    top.matrix_world = rig.marks[f"Hand_{hand}"].matrix_world @ grip.matrix_local.inverted()
    bpy.context.view_layer.update()


def aim_pose(rig, top):
    rig.pose(0, **crew.aim_long(rig))
    hold(rig, 0, top)


def in_hand(rig, top):
    """How deep the hands sink into the held tool: skin points inside it, and the deepest one."""
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    parts = []
    for ob in top.children_recursive:
        if ob.type == "MESH" and not kit.is_solid(ob):
            me = ob.evaluated_get(deps).to_mesh()
            parts.append((ob.name, BVHTree.FromPolygons([ob.matrix_world @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])))
    for body in rig.bodies:
        ev = body.evaluated_get(deps)
        pts = [ev.matrix_world @ v.co for v in ev.to_mesh().vertices]
        for name, tree in parts:
            deep = []
            for p in pts:
                q, n, _, d = tree.find_nearest(p, .05)
                if q is not None and (p - q).dot(n) < 0:
                    deep.append(d)
            print("CHECK in hand:", body.name, name, "points inside", len(deep), "deepest mm", round(max(deep, default=0) * 1000, 1))


def main():
    kit.VIEWS[:] = [v for v in kit.VIEWS if v != "check"]
    tops = {"two_halves": two_halves(), "plumbline": plumbline(), "proving_slate": proving_slate()}
    for name, top in tops.items():
        meshes = [o for o in top.children_recursive if o.type == "MESH"]
        for ob in meshes:
            kit.unwrap(ob)
        markers = [o for o in top.children_recursive if o.type == "EMPTY"]
        for ob in markers:                 # each file uses the plain marker names
            ob.name = ob.name.split(".")[0]
        held = {o: o.name.split(".")[0] for o in markers}
        for other in bpy.data.objects:
            if other.type == "EMPTY" and other not in held and other.name.split(".")[0] in held.values():
                other.name = other.name.split(".")[0] + ".other"
        for ob, n in held.items():
            ob.name = n
        print("BUILD equipment", name, kit.triangles(meshes), [o.name for o in markers])
        others = [o for o in kit.ANIMATED if o not in top.children_recursive]
        keep = list(kit.ANIMATED)
        kit.ANIMATED[:] = [o for o in keep if o not in others]
        kit.export(top, name + ".glb", 46)
        kit.ANIMATED[:] = keep
    # ---- pictures
    cam = crew.studio(center=(0, 0, .1), size=(1600, 900))
    kit.show()
    laid = (("two_halves", (-.02, .27, .055)), ("plumbline", (.02, -.04, .085)), ("proving_slate", (.66, .06, .06)))
    for name, at in laid:
        tops[name].matrix_world = Matrix.Translation(at) @ Matrix.Rotation(math.radians(-90 if name != "proving_slate" else 0), 4, "Z") @ Matrix.Rotation(math.radians(90 if name == "two_halves" else -90), 4, "Y")
        bpy.context.view_layer.update()    # each lies on the surface, whatever part of it touches first
        low = min((o.matrix_world @ v.co).z for o in tops[name].children_recursive if o.type == "MESH" and not kit.is_solid(o) for v in o.data.vertices)
        tops[name].location.z -= low
    if not kit.VIEWS or "19_equipment" in kit.VIEWS:
        kit.aim(cam, 0, 55, 3.1, (.08, .08, .02))
        kit.shoot("19_equipment")
    rig = crew.make_oshene()
    rig.show()
    aim_pose(rig, tops["plumbline"])
    if "check" in kit.ARGS:
        in_hand(rig, tops["plumbline"])
    for name in ("two_halves", "proving_slate"):
        for ob in tops[name].children_recursive:
            ob.hide_render = True
    scene = kit.scene
    scene.render.resolution_x, scene.render.resolution_y = 900, 1200
    if not kit.VIEWS or "20_equipment_held" in kit.VIEWS:
        for ob in bpy.data.objects:
            if ob.type == "LIGHT":
                ob.location.z += 1.0
        kit.aim(cam, -42, 6, 5.0, (-.05, -.15, 1.03))
        kit.shoot("20_equipment_held")
    if "test_hands" in kit.VIEWS:
        for i, (az, el) in enumerate(((-60, 5), (30, -25), (80, 30))):
            kit.aim(cam, az, el, 1.35, (-.05, -.42, 1.19))
            kit.shoot(f"test_hands_{i}")
    print("BUILD OK")


if __name__ == "__main__":
    main()
