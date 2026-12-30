"""Moves a person, a visiting craft and every clip through the finished files. run_blender.py verify.py [name ...]
Reads the exported .glb files only. Lines with PROBLEM need a look."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from civkit import *
import shapes

from mathutils.bvhtree import BVHTree

SHIPS = ("slow_and_certain", "the_scenic_route", "stubborn_ounce", "kitchen_table", "nearest_hand", "every_half_hour", "kitchen_table_derelict", "slow_and_certain_damaged")
ROOMS = (("kitchen_table_engine_room", "kitchen_table"), ("nearest_hand_ward", "nearest_hand"))
bad = 0


def problem(*a):
    global bad
    bad += 1
    print("  PROBLEM", *a)


def load(name):
    """Imports one file; returns its objects by name and, per clip, what each clip moves."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, name + ".glb"))
    ob, clips = {}, {}
    for o in bpy.data.objects:
        ob[o.name] = o
        if o.animation_data:
            m = o.matrix_basis.copy()
            for t in o.animation_data.nla_tracks:
                s = t.strips[0]
                bag = s.action.layers[0].strips[0].channelbag(s.action_slot)
                clips.setdefault(t.name, []).append((o, [(f.data_path, f.array_index, f) for f in bag.fcurves], s.action.frame_range[1]))
            o.animation_data.action = None
            for t in o.animation_data.nla_tracks:
                t.mute = True
            o.matrix_basis = m
    return ob, clips


def play(clips, name, u):
    for o, curves, end in clips.get(name, ()):
        if any(p == "rotation_quaternion" for p, _, _ in curves):
            o.rotation_mode = "QUATERNION"
        for p, i, f in curves:
            getattr(o, p)[i] = f.evaluate(1 + (end - 1) * u if end > 1 else end * u)


def tree(objects):
    vs, fs = [], []
    for o in objects:
        n, w = len(vs), o.matrix_world
        vs += [w @ v.co for v in o.data.vertices]
        fs += [[n + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(vs, fs) if fs else None


def helper(o):
    return o.name.startswith(("Collision", "Trigger", "Icosphere"))


def person_box(at, along, w=.58, d=.40, h=1.82):
    along = Vector((along.x, along.y, 0)).normalized()
    side = Vector((-along.y, along.x, 0))
    vs = [at + side * a * w / 2 + along * b * d / 2 + Vector((0, 0, z)) for z in (.12, h) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return BVHTree.FromPolygons(vs, [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])


def walk(label, ob, points, skip=()):
    see = [o for o in ob.values() if o.type == "MESH" and not helper(o) and o.name not in skip]
    hold = [o for o in ob.values() if o.type == "MESH" and o.name.startswith("Collision")]
    for kind, group in (("mesh", see), ("collision", hold)):
        t = tree(group)
        hit = []
        for a, b in zip(points, points[1:]):
            n = max(2, int((b - a).length / .15))
            for i in range(n + 1):
                p = a.lerp(b, i / n)
                if t and person_box(p, b - a).overlap(t):
                    hit.append(tuple(round(v, 1) for v in p))
        if hit:
            who = [o.name for o in group if person_box(Vector(hit[0]), points[-1] - points[0]).overlap(tree([o]))][:3]
            problem(label, kind, "blocks at", hit[0], "to", hit[-1], who)
            box_ = person_box(Vector(hit[0]), points[-1] - points[0])
            for o in group:
                if o.name in who:
                    print("     ", o.name, [tuple(round(v, 2) for v in o.matrix_world @ o.data.polygons[k].center) for _, k in box_.overlap(tree([o]))][:4])
        else:
            print("  ok", label, kind)


def out_of(e):
    return (e.matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized()


def test_ship(name):
    ob, clips = load(name)
    print("\n" + name, len(ob), "objects", len(clips), "clips")
    held = [c for c in clips if c.endswith("_Open") or c == "Gangways_Extend"]
    for c in held:
        play(clips, c, 1)
    bpy.context.view_layer.update()
    for n, e in ob.items():
        if e.type != "EMPTY":
            continue
        if n[:8] in ("Airlock_", "Entry_01") and len(n) in (8, 10) and n[-2:].isdigit():
            p, d = e.matrix_world.translation - Vector((0, 0, 1.2 if n[0] == "E" else 1.02)), out_of(e)
            walk(n, ob, [p + d * 1.6, p - d * 1.9])
        if n == "ShopFront_01":
            p, d = e.matrix_world.translation - Vector((0, 0, 1.12)), out_of(e)
            walk(n, ob, [p + d * 2.4 + Vector((0, 0, .1)), p - d * 2.2])
    if name == "every_half_hour":
        z = ob["Stand_02"].matrix_world.translation.z
        walk("cabin aisle", ob, [Vector((0, 7.3, z)), Vector((0, -7.3, z))])
    for c in held:
        play(clips, c, 0)
    bpy.context.view_layer.update()
    see = [o for o in ob.values() if o.type == "MESH" and not helper(o)]
    whole = tree(see)
    for n, e in ob.items():                                              # a clear straight way in to each collar
        if n.startswith("Port_") and e.type == "EMPTY":
            p, d = e.matrix_world.translation, out_of(e)
            m, _ = axis_frame(p, p + d)
            hit = [r for k in range(24) for r in (1.15, 1.7) if whole.ray_cast(p + d * .1 + m.to_3x3() @ (Vector((math.cos(k * .2618), 0, math.sin(k * .2618))) * r), d, 8 if name == "nearest_hand" and n in ("Port_03", "Port_04") else 60)[0]]
            problem(n, "way in is blocked") if hit else print("  ok", n, "way in")
        if n.startswith(("RCS_", "Main_")) and e.type == "EMPTY":        # nothing of the ship in the exhaust
            p, d = e.matrix_world.translation, out_of(e)
            h = whole.ray_cast(p + d * .5, d, 40 if n[0] == "R" else 200)
            if h[0]:
                near = min(see, key=lambda o: (tree([o]).ray_cast(p + d * .5, d, 200)[3] or 1e9))
                problem(n, "exhaust meets", near.name, "after", round(h[3], 1), "m")
    for c, group in clips.items():                                       # what a clip pushes through anything it did not touch at rest
        movers = {o for o, _, _ in group}
        movers |= {k for o in movers for k in o.children_recursive}
        parts = [o for o in movers if o.type == "MESH" and not helper(o) and "Glow" not in o.name]
        rest = [o for o in see if o not in movers]
        if not parts or not rest or c.endswith("Inner_Open") or c in ("Drive_Ignite", "Drive_Reverse", "FTL_Charge"):
            continue
        trees = {o: tree([o]) for o in rest}
        base = {(a, b) for a in parts for b in rest if tree([a]).overlap(trees[b])}
        new = {}
        for i in range(1, 9):
            play(clips, c, i / 8)
            bpy.context.view_layer.update()
            for a in parts:
                t = tree([a])
                for b in rest:
                    if (a, b) not in base and (a.name, b.name) not in new and t.overlap(trees[b]):
                        new[a.name, b.name] = i / 8
        play(clips, c, 0)
        bpy.context.view_layer.update()
        problem("clip", c, {f"{a} x {b}": u for (a, b), u in list(new.items())[:5]}) if new else print("  ok clip", c)


def test_room(room, ship):
    ob, clips = load(ship)
    hull = [o for n, o in ob.items() if o.type == "MESH" and n in ("Hull", "Hospital_Deck", "Deck")]
    if not hull:
        hull = sorted((o for o in ob.values() if o.type == "MESH" and not helper(o)), key=lambda o: -max(o.dimensions))[:3]
    e = next(o for n, o in ob.items() if n in ("EngineRoom_01", "Ward_01"))
    ew, vs, fs = e.matrix_world.copy(), [], []
    t = tree(hull)
    print("\n" + room, "in", [o.name for o in hull], "at", [round(v, 2) for v in ew.translation])
    ob, clips = load(room)
    so = next(o for n, o in ob.items() if n.startswith("Ship_Origin"))
    gap = (ew.translation + so.matrix_world.translation).length
    print("  Ship_Origin agrees") if gap < .01 else problem("Ship_Origin is off by", gap)
    r = ob["Room"]
    pts = [r.matrix_world @ v.co for v in r.data.vertices]
    mid = sum(pts, Vector()) / len(pts)
    out = []
    for p in pts:
        a = Vector((mid.x, p.y * .96, mid.z)) + ew.translation
        b = p + ew.translation
        h = t.ray_cast(a, b - a, (b - a).length)
        if h[0]:
            out.append((round((b - h[0]).length, 2), tuple(round(v, 1) for v in p)))
    problem(len(out), "of", len(pts), "room corners outside the hull, worst", max(out)) if out else print("  ok fits:", len(pts), "corners inside")
    for c in clips:
        if c.endswith("_Open"):
            play(clips, c, 1)
    bpy.context.view_layer.update()
    for n, o in ob.items():
        if n.startswith("Entry_") and o.type == "EMPTY":
            p, d = o.matrix_world.translation, out_of(o)
            walk(n, ob, [p - d * .9, p + d * .6])
    if "ward" in room:
        walk("isolation door", ob, [Vector((-4.6, 3.0, 0)), Vector((-4.6, 4.95, 0))])
        walk("aisle", ob, [Vector((0, 6.1, 0)), Vector((0, 1.0, 0))])
        walk("to the windows", ob, [Vector((2.6, 1.0, 0)), Vector((2.6, -5.9, 0))])
    else:
        walk("gallery", ob, [Vector((-1.55, -3.0, 2.8)), Vector((-2.15, -2.6, 2.8)), Vector((-2.15, 1.0, 2.8))])
        walk("lower floor", ob, [Vector((1.2, -3.1, 0)), Vector((1.45, -2.6, 0)), Vector((1.45, 1.5, 0))])


names = [n for n in ARGS if n in SHIPS] or ([] if "rooms" in ARGS else SHIPS)
for n in names:
    if os.path.exists(os.path.join(HERE, n + ".glb")):
        test_ship(n)
if "rooms" in ARGS or len(names) == len(SHIPS):
    for a in ROOMS:
        test_room(*a)
print("\nPROBLEMS", bad)
