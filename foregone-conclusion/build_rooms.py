"""Builds the engine room and the medical bay ("Returns") of the Foregone Conclusion.

Run:  python ..\\tools\\run_blender.py build_rooms.py engine|medical   optional: --only 62_engine_room (or none)  --out DIR  --draft
Each room's origin is on its floor at the middle, forward -Y. An empty named Ship_Origin shows where it lies in the ship.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hull import *  # noqa: E402,F403

ONLY, OUT = options(sys.argv)
WHICH = "medical" if "medical" in sys.argv else "engine"
scene = start()
root = empty("ForegoneConclusion" + ("EngineRoom" if WHICH == "engine" else "MedicalBay"), 2)


def part(bm, name, at=(0, 0, 0), parent=root):
    at = Vector(at)
    bmesh.ops.translate(bm, verts=bm.verts, vec=-at)
    o = finish(bm, name, parent)
    o.location = at
    return o


def bent(bm, pts, r, mat, seg=10):
    """Pipe through a list of points with ball corners."""
    for a, b in zip(pts, pts[1:]):
        a, b = Vector(a), Vector(b)
        rod(bm, a, b, r, mat, seg)
    for p in pts[1:-1]:
        turned(bm, frame(Vector(p), Z, X), [(r * .4, -r * .95), (r * 1.02, -r * .4), (r * 1.02, r * .4), (r * .4, r * .95)], mat, seg)


def railing(bm, pts, z, h=1.05):
    for a, b in zip(pts, pts[1:]):
        a, b = Vector((*a, z)), Vector((*b, z))
        for q, r, m in ((h, .028, PALE), (h * .55, .018, STEEL)):
            rod(bm, a + Z * q, b + Z * q, r, m, 8)
        n = max(1, round((b - a).length / 1.5))
        for i in range(n + 1):
            p = a.lerp(b, i / n)
            rod(bm, p, p + Z * h, .022, STEEL, 6)
        d = (b - a).normalized()
        plate(bm, frame((a + b) / 2 + Z * .06, d.cross(Z), Z), 0, 0, (b - a).length, .11, .012, SLATE, .003, base=-.012)


def screen(bm, m, w, h, seed, n=6):
    plate(bm, m, 0, 0, w, h, .05, GRAPH, .02, base=-.02)
    plate(bm, m, 0, 0, w - .08, h - .08, .056, SOOT, .006, base=0)
    r = random.Random(seed)
    for k in range(n):
        v = (k + .5) / n * (h - .16) - (h - .16) / 2
        L = (w - .2) * r.uniform(.3, 1)
        plate(bm, m, -(w - .2) / 2 + L / 2, v, L, (h - .16) / n * .38, .062, CORE if k % 3 else PALE, .001, base=.05)


def person_check(places, solids, h=2.06, r=.27):
    for n, (x, y, z) in places.items():
        t = helper_box("tmp", (x - r, x + r), (y - r, y + r), (z + .06, z + h), None)
        bpy.context.view_layer.update()
        c = clashes(trees([t]), solids)
        bpy.data.objects.remove(t)
        print("STAND CHECK", n, c or "clear")


def end(objs, filename, views, lamps):
    REST = {o: (o.location.copy(), Vector((0, 0, 0)) if o.type == "MESH" else o.rotation_euler.copy(), Vector((1, 1, 1))) for o in objs}
    unwrap([o for o in objs if o.type == "MESH"])
    print("ROOM TRIS", tri_count(root), "materials", len({m.name for o in objs if o.type == "MESH" for m in o.data.materials}))
    export(root, filename + ".glb")
    starfield()
    cam = camera_and_look()
    cam.data.clip_start = .03
    scene.eevee.shadow_resolution_scale = .4
    for a in lamps:
        lamp("RoomLamp", *a[:3], **a[3])
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, filename + ".blend"), compress=True)
    for n, l, t, lens, c, f in views:
        if (n not in ONLY) if ONLY else (n.startswith("x_") and "--draft" not in sys.argv):
            continue
        solo(objs, REST, c, f)
        cam.data.lens = lens
        aim(cam, l, t)
        shoot(OUT, n)


exec(compile(open(os.path.join(HERE, f"room_{WHICH}.py"), encoding="utf8").read(), f"room_{WHICH}.py", "exec"))
