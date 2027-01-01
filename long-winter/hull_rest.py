"""What build_hull.py does when the hull stands: collision, the views through the windows, clips, the file and the pictures. Not a script of its own."""
import math
import os

import bpy
from mathutils import Matrix, Vector

V = Vector


def bodies(h):
    """What a craft or a floating person bumps into: each prism as one body, and walls round every space that one can enter."""
    form, kit = h["kit"], h["kit"]
    root, HULL = h["root"], h["HULL"]

    def prism(name, body, parent=HULL, skin=.12):
        out = h["shrink"](body.o, -skin)
        kit.collider(name, parent, [(x, body.bow(*p) - .35, z) for p, (x, z) in zip(body.o, out)] + [(x, body.stern, z) for x, z in out])
    prism("Collision_Section_01", h["WATCH"])
    for n, (name, (ang, *_)) in enumerate(h["HOUSES"].items()):
        o = h["hexagon"](8.6, *h["centre"](ang, 10))
        prism(f"Collision_Section_{3 + n * 3:02d}", h["houses"][name])
        for k, (a, b) in enumerate(((-4, 16), (28, 40))):
            prism(f"Collision_Section_{4 + n * 3 + k:02d}", h["Body"](o, a, b))
    prism("Collision_Section_02", h["CORE"])
    for n, w in enumerate(h["wards"].values()):
        prism(f"Collision_Section_{18 + n:02d}", w, bpy.data.objects[f"Shelter_{n + 1:02d}"])
    o, KEEL = h["keel_line"], h["KEEL"]
    inner = KEEL.i
    for k in range(6):                                # the walls of the bay; the front stays open
        a, b, c, d = o[k], o[(k + 1) % 6], inner[(k + 1) % 6], inner[k]
        kit.collider(f"Collision_Bay_Wall_{k + 1:02d}", HULL, [(x, y, z) for x, z in (a, b, c, d) for y in (-40, -22)])
    kit.collider("Collision_Bay_Floor", HULL, kit.box_points((0, -31, -18.5), (14.6, 18, .4)))
    kit.collider("Collision_Section_22", HULL, [(x, y, z) for x, z in o for y in (-22, -2)])
    for i, (p, q) in enumerate(zip(h["TAPER"], h["TAPER"][1:])):
        kit.collider(f"Collision_Section_23_{'abc'[i]}", HULL, [(x, y, z + dz) for y, v, c, e, z in (p, q) for x, dz in ((v, 0), (-v, 0), (c, e), (-c, e), (c, -e), (-c, -e))])
    kit.collider("Collision_Section_24", HULL, [(x, y, z) for x, z in h["hexagon"](5.2, 0, -7.1) for y in (-33.6, 39)])
    for i, y in enumerate((-10, -6, 18, 22, 26)):
        ring = h["turned"](22.3, 0, True)
        for k, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1])):
            kit.collider(f"Collision_FTL_Collar_{i + 1:02d}_{'abcdef'[k]}", HULL, [(p * f) + V((0, y + e, 0)) for p in (a, b) for f in (1, .84) for e in (-1.2, 1.2)])
    for i, (x, z) in enumerate(h["engines"]):
        kit.collider(f"Collision_Engine_{i + 1:02d}", HULL, [(x + r * math.cos(math.tau * k / 8), y, z + r * math.sin(math.tau * k / 8)) for k in range(8) for y, r in ((39.5, 2.3), (47.4, 2.46))])
    kit.collider("Collision_FTL_Emitter", HULL, [(r * math.cos(math.tau * k / 8), y, r * math.sin(math.tau * k / 8)) for k in range(8) for y, r in ((43, 6.6), (49.5, 6.2), (57, .8))])
    L, W = h["LOCK_Y"], h["WARM"]
    for i, s in enumerate((1, -1)):
        for k, (c, size) in enumerate((((10.6, L - 2.04, W + 1.2), (4.2, .32, 3.1)), ((10.6, L + 2.04, W + 1.2), (4.2, .32, 3.1)), ((10.6, L, W - .19), (4.2, 4.4, .36)), ((10.6, L, W + 2.85), (4.2, 4.4, .3)),
                                       ((12.55, L - 1.43, W + 1.2), (.3, 1.55, 3.1)), ((12.55, L + 1.43, W + 1.2), (.3, 1.55, 3.1)), ((12.55, L, W + 2.68), (.3, 1.3, .64)))):
            kit.collider(f"Collision_Airlock_{i + 1:02d}_{'abcdefg'[k]}", HULL, kit.box_points((s * c[0], c[1], c[2]), size))


def clips(h):
    """Idle, Drive_Ignite and FTL_Charge. Light comes up and dies down by the size of what glows, so it needs nothing from an engine."""
    for o in bpy.data.objects:
        n = o.name
        if n.startswith("EngineLight_"):
            i = int(n[-2:])
            h["animate"](o, "Drive_Ignite", "scale", [(1, (.55, .35, .55)), (18 + i * 3, (.90, .7, .90)), (30 + i * 3, (.75, .5, .75)), (60 + i * 3, (1.06, 1.05, 1.06)), (90, (1, 1, 1))])
        elif n.startswith("FTLCore_"):
            i = int(n[-2:])
            h["animate"](o, "FTL_Charge", "scale", [(1, (1, 1, 1)), (8 + i * 9, (.985, .8, .985)), (16 + i * 9, (1.012, 1.35, 1.012)), (90, (1.008, 1.2, 1.008))])
        elif n == "WatchLamp":                        # its bearings are old: it trembles a little with the stove's pump
            h["animate"](o, "Idle", "rotation_euler", [(1, (0, 0, 0)), (60, (0, 0, .004)), (120, (0, 0, 0)), (180, (0, 0, -.004)), (240, (0, 0, 0))])


def make(h):
    kit, OUT, PICK, root = h["kit"], h["OUT"], h["PICK"], h["root"]
    if "plain" not in PICK:
        import window_views
        window_views.make(h)
    bodies(h)
    clips(h)
    if "model" in PICK:
        h["export"](os.path.join(OUT, "long_winter.glb"), root)
        bpy.context.view_layer.update()
        kit.check_propulsion(root, 40)
        print("TRIANGLES", sum(len(p.vertices) - 2 for o in root.children_recursive if o.type == "MESH" and not o.name.startswith(("Collision", "Trigger")) for p in o.data.polygons), flush=True)
    pics = [p for p in PICK if p not in ("model", "bake", "plain")]
    if pics:
        import look
        look.take(pics, OUT, VIEWS, far="far" in pics)


VIEWS = {                                             # eye, what it looks at, lens in mm
    "ahead": ((15, -190, -42), (0, -30, -2.5), 92), "ahead_low": ((-6, -130, -62), (0, -30, -2), 44), "side": ((150, -18, 4), (0, 0, -1), 46), "three_quarter": ((92, -122, 34), (0, -3, -3), 48),
    "aft": ((-80, 125, 40), (0, 2, -3), 48), "airlock": ((27, -18, -10), (11, -6.5, -13), 40), "chin": ((9, -74, -7), (0, -50, -1.5), 40), "plates": ((27, -40, 12), (9, -24, 5), 35),
    "roof": ((7, -62, 15), (0, -38, 8), 28), "window": ((9.5, -47.5, 5.2), (8.2, -38, 4.2), 30), "hundred": ((62, -128, 18), (0, -28, -3), 70), "line": ((16.5, -12, -12.2), (11, -6.2, -12.9), 28)}
