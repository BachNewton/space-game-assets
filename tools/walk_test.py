"""Walks through a ship: can a person get from every room to every other, without a step, a gap or a missing wall on the way?

    python tools/run_blender.py tools/walk_test.py common-resolve
    python tools/run_blender.py tools/walk_test.py open_door             a station: every room with a model is walked by itself, its stairs and galleries too

It reads floor-plans/<ship>.json, loads the hallways and every room that is finished, puts each where the plan has it, opens the doors and sends
a person 0.6 m wide and 1.9 m tall through, by collision alone. Then it checks what the eye would catch:
    doors        the clear opening is where the plan puts it, and as wide
    floors       no step above 2 cm and no gap, at every door and along every hallway
    walls        nobody sees or falls out of the ship: every line of sight ends on a surface
    rooms        nothing of a room stands in a hallway, and its Ship_Origin puts it where the plan does
Lifts and ladders join the decks at their markers <name>_Stop_<deck>. A room without a model counts as reached when a person stands in its door.
    ports        where the plan gives a port a gangway, a crouching person (1.3 m tall) gets through it to the collar, pulled in and extended
In a station's room a person starts at Entry_01 and must get to every door and to every Seat_, Stand_, Interact_ and Entry_ of the room, on every level of it.
Nobody may fall: wherever one can walk, the next step leads onto a floor or ends at something solid.
Ends with exit code 1 if anything is wrong.
"""
# farm below: *.glb
# farm also: floor-plans/*.json
import glob
import json
import math
import os
import re
import sys
from collections import defaultdict, deque

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SHIP = [a for a in sys.argv if os.path.exists(os.path.join(ROOT, "floor-plans", a + ".json"))][-1]
STATION = not os.path.isdir(os.path.join(ROOT, SHIP))
FOLDER = next((a.split("=")[1] for a in sys.argv if a.startswith("from=")), os.path.join(ROOT, SHIP))                   # from=<folder>: try models that lie elsewhere first
NEW = next((a.split("=")[1] for a in sys.argv if a.startswith("plan=")), None)                                        # plan=<new.json>: a layout that isn't in floor-plans/ yet; then only models in from=<folder> count
PLAN = json.load(open(NEW or os.path.join(ROOT, "floor-plans", SHIP + ".json"), encoding="utf8"))
FLOOR = {d["id"]: d["floor"] for d in PLAN["decks"]}
HALL = {c["id"]: c for c in PLAN["connectors"]}
ROOM = {r["id"]: r for r in PLAN["rooms"]}


def level(c, x, y):
    """How high a passage's floor lies at a place; stairs count as the ramp over their steps."""
    if "slope" not in c:
        return c.get("floor", FLOOR[c["deck"]])
    (ax, ay, az), (bx, by, bz) = c["slope"]
    t = ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2)
    return az + min(max(t, 0), 1) * (bz - az)


def climbing(x, y):
    """Whether a passage climbs at this place."""
    for c in HALL.values():
        if "slope" in c:
            (ax, ay, _), (bx, by, _) = c["slope"]
            t, o = ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2), list(zip(*c["outline"]))
            if -.25 < t < 1.25 and min(o[0]) - .35 <= x <= max(o[0]) + .35 and min(o[1]) - .05 <= y <= max(o[1]) + .05:
                return True
    return False


FILES = dict(bridge="Bridge", briefing="Briefing", medical_bay="Medical", engine_room="Engine", science_lab="Science_Lab", transporter="Transporter", security="Security", commons="Commons",
             crew_quarters="Crew_Quarters", officer_quarters="Officer_Quarters", cargo="Cargo", airlock="Airlock", warm_room="Warm")
WIDE, TALL, CELL = .60, 1.90, .10
problems, notes = [], []


def wrong(text):
    problems.append(text)
    print("WRONG", text, flush=True)


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


def plain(o):
    return o.name.split(".")[0]


def pose(objects, ending, end=True):
    """Every mechanism whose clip ends like this goes to its last or first pose."""
    for o in objects:
        if not o.animation_data:
            continue
        o.animation_data.action = None           # the importer leaves one clip running
        for track in o.animation_data.nla_tracks:
            track.mute = True
            if re.sub(r"\.\d+$", "", track.name).endswith(ending) and track.strips:
                act = track.strips[0].action
                for fc in act.layers[0].strips[0].channelbag(track.strips[0].action_slot).fcurves:
                    getattr(o, fc.data_path)[fc.array_index] = fc.evaluate(act.frame_range[1 if end else 0])


def under(o, test):
    while o:
        if test(plain(o)):
            return True
        o = o.parent
    return False


class Soup:
    """Triangles in one tree, each with the node it came from."""

    def __init__(self):
        self.v, self.f, self.of = [], [], []

    def add(self, o, shift=(0, 0, 0)):
        k, M = len(self.v), Matrix.Translation(shift) @ o.matrix_world
        self.v += [M @ v.co for v in o.data.vertices]
        self.f += [[k + i for i in p.vertices] for p in o.data.polygons]
        self.of += [plain(o)] * len(o.data.polygons)

    def done(self):
        self.tree = BVHTree.FromPolygons(self.v, self.f)
        return self

    def hit(self, a, d, far=200):
        p, n, i, q = self.tree.ray_cast(Vector(a), Vector(d), far)
        return (p, self.of[i], q) if p else None


# ================================================================ the person
ring = [(WIDE / 2 * math.cos(a), WIDE / 2 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 13)[:-1]]
faces = [[k, (k + 1) % 12, 12 + (k + 1) % 12, 12 + k] for k in range(12)] + [list(range(12))[::-1], list(range(12, 24))]


def touches(x, y, z):
    vs = [(x + a, y + b, z + h) for h in (.06, TALL) for a, b in ring]
    return body.tree.overlap(BVHTree.FromPolygons(vs, faces))


def fits(x, y, z):
    on = touches(x, y, z)
    return not on or (STATION or climbing(x, y)) and climbs(x, y, z, {body.of[i] for i, _ in on})


def climbs(x, y, z, on):
    """On stairs the legs bend: whatever the lower body meets must be what the feet stand on, no further than a step up or down."""
    hits = [h for a, b in ring + [(0, 0)] if (h := body.hit((x + a + .003, y + b + .007, z + .5), (0, 0, -1), .9))]
    if on - {h[1] for h in hits if abs(h[0].z - z) < .32} or max(h[0].z for h in hits) - min(h[0].z for h in hits) < .03:
        return False
    vs = [(x + a, y + b, z + h) for h in (.45, TALL) for a, b in ring]
    return not body.tree.overlap(BVHTree.FromPolygons(vs, faces))


def ground(x, y, z):
    for a, b in ((.003, .007), (-.011, .003), (.007, -.011)):      # a ray may slip through the seam of two boxes
        h = body.hit((x + a, y + b, z + .5), (0, 0, -1), .9)
        if h:
            return h[0].z


cell = lambda x, y, z: (round(x / CELL), round(y / CELL), round(z / .5))     # noqa: E731
links, been, steps = defaultdict(list), {}, {}


def flood(start):
    z = ground(*start)
    if z is None or not fits(start[0], start[1], z):
        return
    todo = deque([(round(start[0] / CELL), round(start[1] / CELL), z)])
    been[cell(start[0], start[1], z)] = z
    while todo:
        i, j, z = todo.popleft()
        for q in links.get(cell(i * CELL, j * CELL, z), ()):
            g = ground(*q)
            k = cell(q[0], q[1], q[2])
            if g is not None and k not in been and fits(q[0], q[1], g):
                been[k] = g
                todo.append((round(q[0] / CELL), round(q[1] / CELL), g))
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            x, y = (i + di) * CELL, (j + dj) * CELL
            k = cell(x, y, z)
            if k in been:
                continue
            g = ground(x, y, z)
            if g is None or abs(g - z) > .22 or cell(x, y, g) in been or not fits(x, y, max(g, z)):
                continue
            if abs(g - z) > .02:
                steps[k] = (x, y, g, g - z)
            been[cell(x, y, g)] = g
            todo.append((i + di, j + dj, g))


def reached(x, y, z, near=.25):
    n = math.ceil(near / CELL)
    return any((round(x / CELL) + a, round(y / CELL) + b, round(z / .5)) in been for a in range(-n, n + 1) for b in range(-n, n + 1))


# ================================================================ a station: its rooms lie in files of their own beside it, and its glass, shutters and doors in the station's
if STATION:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    home = os.path.dirname(next(iter(glob.glob(os.path.join(ROOT, "*", SHIP + ".glb"))), FOLDER + "/"))
    find = lambda n: next(p for p in (os.path.join(FOLDER, n), os.path.join(home, n)) if os.path.exists(p))     # noqa: E731
    hull, hidden = load(find(SHIP + ".glb")), ("Collision", "Trigger", "Icosphere")
    for r, c in ROOM.items():
        if not c.get("file"):
            continue
        new = load(find(c["file"]))
        bpy.context.view_layer.update()
        M = next(o for o in new if plain(o) == "Ship_Origin").matrix_world.inverted()
        for o in [o for o in new if o.parent is None]:
            o.matrix_world = M @ o.matrix_world
        pose(new + hull, "_Open", end=False)
        bpy.context.view_layer.update()
        closed, body = Soup(), Soup()
        xs, ys = zip(*c["outline"])
        z0 = FLOOR[c["deck"]]

        def beside(o):                           # a part of the station that reaches into the room or its walls
            b = [o.matrix_world @ Vector(q) for q in o.bound_box]
            return all(min(v[i] for v in b) < hi + 4 and max(v[i] for v in b) > lo - 4 for i, lo, hi in ((0, min(xs), max(xs)), (1, min(ys), max(ys)), (2, z0, z0 + c["height"])))

        around = [o for o in hull if o.type == "MESH" and beside(o) and not under(o, lambda n: n.startswith("View_"))]
        for o in new + around:
            if o.type == "MESH" and not plain(o).startswith(hidden):
                closed.add(o)
        closed.done()
        pose(new, "_Open")                       # the doors open; the station's own blast doors, bulkheads and shutters stay as they are at rest
        bpy.context.view_layer.update()
        for o in new + around:
            if o.type == "MESH" and plain(o).startswith("Collision") and not plain(o).startswith("Collision_Scanner"):       # its light lets everybody through who is unarmed
                body.add(o)
        body.done()
        been.clear()
        steps.clear()
        at = {plain(o): o.matrix_world.translation.copy() for o in new if re.match(r"(Seat|Stand|Interact|Entry)_", plain(o))}
        flood(at["Entry_01"])
        levels = defaultdict(int)
        for z in been.values():
            levels[round(z * 2) / 2] += 1
        print(f"WALKED {r}: {len(been) * CELL * CELL:.0f} m2 from its entry; by height " + ", ".join(f"{z:+.1f} m: {n * CELL * CELL:.0f} m2" for z, n in sorted(levels.items()) if n > 50), flush=True)
        near = defaultdict(list)                 # where one can walk, sorted into squares of 2 m
        for k, z in been.items():
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    near[(round(k[0] * CELL / 2) + a, round(k[1] * CELL / 2) + b)].append((k, z))
        for n, p in sorted(at.items()):          # a seat is reached from where its sitter's feet are, a thing to use from an arm's length
            far = .95 if n.startswith("Seat") else .9 if n.startswith("Interact") else .35
            if not any(abs(z - p.z) < 1.9 and math.hypot(k[0] * CELL - p.x, k[1] * CELL - p.y) < far for k, z in near[(round(p.x / 2), round(p.y / 2))]):
                wrong(f"{r}: nobody gets to {n} at ({p.x:.1f}, {p.y:.1f}, {p.z:.1f})")
        for d in PLAN["doors"]:
            if r in d["between"] and not reached(*d["at"], FLOOR[d["deck"]], .45):
                wrong(f"{r}: nobody gets to {d['id']}")
        falls, out_ = [], []
        for n, ((i, j, _), z) in enumerate(list(been.items())):
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                x, y = (i + di) * CELL, (j + dj) * CELL
                if cell(x, y, z) in been or any((i + di, j + dj, round(z / .5) + k) in been for k in (-1, 1)):
                    continue
                g = ground(x, y, z)
                if (g is None or g < z - .22) and fits(x, y, z):       # nothing holds anybody back, and nothing is there to stand on
                    falls.append((round(x, 1), round(y, 1), round(z, 1)))
            if n % 17 == 0:
                p = Vector((i * CELL, j * CELL, z + 1.6))
                for a in range(12):
                    for e in (-.5, 0, .5):
                        q = a * math.pi / 6 + n
                        if not closed.hit(p, (math.cos(q), math.sin(q), e), 1500):
                            out_.append((round(p.x, 1), round(p.y, 1), round(p.z, 1), round(math.degrees(q) % 360), e))
        doorsteps = [Vector((*d["at"], FLOOR[d["deck"]])) for d in PLAN["doors"] if r in d["between"]]           # behind a door comes a room or a hallway that has no model yet
        falls = [f for f in falls if all((Vector(f) - p).length > 1.6 for p in doorsteps)]
        if falls:
            spots = {tuple(round(v / 2) for v in f): f for f in falls}
            wrong(f"{r}: one can fall at {len(falls)} places, near " + ", ".join(map(str, list(spots.values())[:12])))
        notes.append(f"{r}: {len(out_)} looks of {len(been) // 17 * 36} end in open space" + (f", for example from {out_[0]}" if out_ else ""))
        for o in new:
            bpy.data.objects.remove(o)
    for n in notes:
        print("NOTE", n)
    print("PASS: a person can walk everywhere in the rooms that are built" if not problems else f"{len(problems)} things to put right")
    sys.exit(bool(problems))

# ================================================================ load and place
bpy.ops.wm.read_factory_settings(use_empty=True)
stem = SHIP.replace("-", "_")
find = lambda n: next((p for p in (os.path.join(FOLDER, n), *([] if NEW else [os.path.join(ROOT, SHIP, n)])) if os.path.exists(p)), None)     # noqa: E731
halls = load(find(stem + "_hallways.glb"))
bpy.context.view_layer.update()
node = {plain(o): o for o in halls}
rooms = {}
for end, name, origin in [(end, name, "Ship_Origin") for end, name in FILES.items()] + [("airlock", f"Airlock_{k:02d}", f"Ship_Origin_{k:02d}") for k in range(2, 9)]:      # one airlock stands for all of them
    path = find(f"{stem}_{end}.glb")
    if not path or "Room_" + name not in ROOM:
        continue
    new = rooms["Room_" + name] = load(path)
    bpy.context.view_layer.update()
    so = next((o for o in new if plain(o) == origin), None) or next((o for o in new if plain(o) == "Ship_Origin_01"), None)
    M = so.matrix_world.inverted() if so else Matrix()
    for o in [o for o in new if o.parent is None]:
        o.matrix_world = M @ o.matrix_world
    bpy.context.view_layer.update()
    off = []                                     # where its own doors are, against the doors of the plan
    for d in PLAN["doors"]:
        front = node.get(d["id"])
        if "Room_" + name in d["between"]:
            its = front.get("door_in_room") if front else None
            o = next((o for o in new if plain(o) == (its or d["id"])), None) or next((o for o in new if plain(o) == "Ship_" + d["id"]), None)
            pair = [o] if o else [q for q in new if plain(q) in (f"{its or d['id']}_P", f"{its or d['id']}_S")]
            if pair:
                p = sum((q.matrix_world.translation for q in pair), Vector()) / len(pair)
                off.append(Vector((d["at"][0] - p.x, d["at"][1] - p.y, FLOOR[d["deck"]] - p.z)))
    if off:
        m = sum(off, Vector()) / len(off)
        said = re.search(r"moved by \(([-\d.]+), ([-\d.]+), ([-\d.]+)\)", ROOM["Room_" + name].get("note", ""))
        if said and (Vector(float(v) for v in said.groups()) - m).length < .2:
            m = Vector(float(v) for v in said.groups())      # the plan's own words, to the centimeter
        if m.length > .15:
            wrong(f"Room_{name}: its Ship_Origin puts it {m.length:.2f} m from its place in the plan. Move the room by ({m.x:+.2f}, {m.y:+.2f}, {m.z:+.2f}), which means Ship_Origin by the opposite")
            for o in [o for o in new if o.parent is None]:
                o.matrix_world = Matrix.Translation(m) @ o.matrix_world
    else:
        notes.append(f"Room_{name}: none of its doors has a node to check its place by")
for r, c in ROOM.items():                        # a room that lies in the model of another one, such as the counselor's in the medical bay
    if r not in rooms and any(c.get("file") == f"{stem}_{end}.glb" and "Room_" + name in rooms for end, name in FILES.items()):
        rooms[r] = []
bpy.context.view_layer.update()
everything = halls + [o for r in rooms.values() for o in r]


def tiles(outline):
    ys = sorted({round(p[1], 3) for p in outline})
    for y0, y1 in zip(ys, ys[1:]):
        m = (y0 + y1) / 2
        xs = sorted(a[0] + (b[0] - a[0]) * (m - a[1]) / (b[1] - a[1]) for a, b in zip(outline, outline[1:] + outline[:1]) if (a[1] > m) != (b[1] > m))
        yield from ((x0, x1, y0, y1) for x0, x1 in zip(xs[::2], xs[1::2]))


# what of a room stands in a hallway, more than a door frame may
drop = set()
solid_ = lambda o: plain(o).startswith("Collision") and not under(o, lambda n: n.startswith("Corridor"))     # noqa: E731
for r, objects in rooms.items():
    for o in objects:
        if o.type != "MESH" or plain(o).startswith(("Trigger", "Icosphere")) or not len(o.data.vertices):
            continue
        co = np.empty(len(o.data.vertices) * 3)
        o.data.vertices.foreach_get("co", co)
        co = np.c_[co.reshape(-1, 3), np.ones(len(co) // 3)] @ np.array(o.matrix_world).T
        for h in HALL.values():
            if h["kind"] != "hallway":
                continue
            z = FLOOR[h["deck"]]
            deep = 0
            for x0, x1, y0, y1 in tiles(h["outline"]):
                ok = (co[:, 2] > z + .05) & (co[:, 2] < z + h["height"]) & (co[:, 0] > x0) & (co[:, 0] < x1) & (co[:, 1] > y0) & (co[:, 1] < y1)
                if ok.any():
                    deep = max(deep, float(np.minimum(np.minimum(co[ok, 0] - x0, x1 - co[ok, 0]), np.minimum(co[ok, 1] - y0, y1 - co[ok, 1])).max()))
            if deep > .12 and solid_(o):
                wrong(f"{r}: {plain(o)} reaches {deep:.2f} m into {h['id']} and must be cut back to its edge")
            elif deep > .17:
                wrong(f"{r}: {plain(o)} stands up to {deep:.2f} m inside {h['id']} and must go")
                drop.add(o)
    # colliders of a removed stub go with it, as do its floor and light
solid = lambda o: o.type == "MESH" and plain(o).startswith("Collision") and o not in drop     # noqa: E731
seen = lambda o: o.type == "MESH" and not plain(o).startswith(("Collision", "Trigger", "Icosphere")) and o not in drop and not under(o, lambda n: n.startswith("Corridor"))     # noqa: E731

closed = Soup()
for o in everything:
    if seen(o):
        closed.add(o)
hull = load(find(stem + ".glb")) if find(stem + ".glb") else []
bpy.context.view_layer.update()
for o in hull:                                   # what the ship itself closes: the bays' doors, the airlocks' outer doors, its skin. What stands in for a room doesn't count
    if seen(o) and not under(o, lambda n: n.startswith("View_")):
        closed.add(o)
closed.done()
pose(everything, "_Open")
bpy.context.view_layer.update()
body, look = Soup(), Soup()
cars = {c["id"]: [o for o in halls if under(o, lambda n: n == c["id"])] for c in HALL.values() if c["kind"] == "lift"}
for o in everything:
    if solid(o):
        body.add(o)
    if seen(o):
        look.add(o)
for name, parts in cars.items():                 # a car at every stop
    z = node[name].matrix_world.translation.z
    for deck in HALL[name]["stops"]:
        stop = node[f"{name}_Stop_{deck}"].matrix_world.translation
        if abs(stop.z - z) > .01:
            for o in parts:
                if solid(o):
                    body.add(o, (0, 0, stop.z - z))
body.done()
look.done()

# ================================================================ the walk
for c in HALL.values():
    if c["kind"] != "hallway":
        ps = [node[f"{c['id']}_Stop_{d}"].matrix_world.translation for d in c["stops"]]
        for p in ps:
            links[cell(*p)] += [tuple(q) for q in ps if q is not p]
for r in PLAN["rooms"]:                          # a room that isn't built yet is crossed from door to door
    if r["id"] not in rooms:
        ps = [(*d["at"], d.get("floor", FLOOR[d["deck"]])) for d in PLAN["doors"] if r["id"] in d["between"]]
        for p in ps:
            links[cell(*p)] += [q for q in ps if q is not p]
where_ = PLAN["connectors"][0]
start = (0.0, sum(p[1] for p in where_["outline"]) / len(where_["outline"]), FLOOR[where_["deck"]])

flood(start)
print(f"WALKED {len(been) * CELL * CELL:.0f} m2 from {where_['id']}", flush=True)


for c in HALL.values():                          # where a hallway is shut
    if c["kind"] == "hallway":
        for x0, x1, y0, y1 in tiles(c["outline"]):
            n = [(x, y) for x in np.arange(x0 + .5, x1 - .4, .5) for y in np.arange(y0 + .5, y1 - .4, .5)]
            ok = [(round(x / CELL), round(y / CELL), round(level(c, x, y) / .5)) in been for x, y in n]
            if n and sum(ok) < .6 * len(n):
                part = [q for q, k in zip(n, ok) if k]
                what = defaultdict(int)
                for x, y in n:
                    for i, _ in touches(x, y, level(c, x, y)):
                        what[body.of[i]] += 1
                wrong(f"{c['id']}: only {sum(ok)} of {len(n)} places between y {y0:.1f} and {y1:.1f} can be walked" + (f", as far as y {min(q[1] for q in part):.1f} to {max(q[1] for q in part):.1f}" if part else "") + f"; there: {', '.join(what)}")


goals, Z_ = {}, Vector((0, 0, 1))
for d in PLAN["doors"]:
    z = d.get("floor", FLOOR[d["deck"]])
    hall = next((HALL[b] for b in d["between"] if b in HALL and HALL[b]["kind"] == "hallway"), None)
    if hall is None:                             # from one room into the next, such as an airlock
        hall = next((ROOM[b] for b in d["between"] if b in rooms), None)
        if hall is None:
            notes.append(f"{d['id']}: between two rooms without a model, {' and '.join(d['between'])}")
            continue
    P = [Vector(p) for p in hall["outline"]]
    at = Vector(d["at"])
    best = None
    for a, b in zip(P, P[1:] + P[:1]):
        t = min(max((at - a).dot((b - a).normalized()), 0), (b - a).length)
        q = a + (b - a).normalized() * t
        if best is None or (q - at).length < best[0]:
            best = (q - at).length, (b - a).normalized(), q
    along, face = best[1], best[2]
    out = (at - face).normalized()
    w, mid = d.get("width", 1.2), Vector((*at, z))
    A, N = Vector((*along, 0)), Vector((*out, 0))
    other = [b for b in d["between"] if b != hall["id"]][0]
    if not reached(at.x, at.y, z, .15):
        what = {body.of[i] for t in np.arange(-1.0, 1.01, .1) for i, _ in touches(*(mid + N * float(t)))}
        wrong(f"{d['id']}: nobody gets through between {' and '.join(d['between'])}: " + (f"{', '.join(sorted(what))} in the way" if what else "the way there is shut"))
    # the clear opening, as the eye sees it, in front of and through the wall
    clear = [s for s in np.arange(-w / 2 - .6, w / 2 + .6, .01) if not look.hit(mid + A * s - N * .6 + Z_ * 1.0, N, .95)]
    gaps = [i for i, (a, b) in enumerate(zip(clear, clear[1:])) if b - a > .015]                                  # only the opening round the middle, not what lies past the walls
    clear = next((c for i, j in zip([-1, *gaps], [*gaps, len(clear) - 1]) if (c := clear[i + 1:j + 1]) and c[0] <= .02 and c[-1] >= -.02), clear)
    if clear:
        width, middle = clear[-1] - clear[0] + .01, (clear[0] + clear[-1]) / 2
        if .05 < w - width <= .12 and abs(middle) <= .03:
            edge = [look.hit(mid + A * s - N * .6 + Z_ * 1.0, N, .95) for s in (clear[0] - .01, clear[-1] + .01)]
            notes.append(f"{d['id']}: {(w - width) * 100:.0f} cm narrower than the plan's {w:.2f} m, because of " + " and ".join(sorted({f"{h[1]} {(h[0] - mid).dot(N):+.2f} m into the wall" for h in edge if h})))
        elif abs(width - w) > .05 or abs(middle) > .03:
            wrong(f"{d['id']}: its clear opening is {width:.2f} m wide and {middle * 100:+.0f} cm off the middle; the plan says {w:.2f} m")
    else:
        wrong(f"{d['id']}: its opening is blocked at 1 m above the floor")
    up = look.hit(mid + Z_ * .5, Z_, 4)
    if up and up[0].z - z < 2.05:
        wrong(f"{d['id']}: only {up[0].z - z:.2f} m high")
    # the floor through it, in a line every 2 cm, until the room has a floor of its own
    far = 1.2 if other in rooms or other in HALL else .05
    if HALL.get(other, {}).get("kind") == "ladder":
        far = .8                                 # after that comes the well
    if HALL.get(other, {}).get("kind") == "lift" and abs(node[other].matrix_world.translation.z - z) > .01:
        far = .0
    gate = z
    for s in (-w * .3, 0, w * .3):
        last = None
        for t in np.arange(-.9, far, .02):
            p = mid + A * s + N * float(t)
            side = HALL.get(hall["id"] if t < 0 else other, {})
            z = level(side, p.x, p.y) if "slope" in side else gate
            p.z = z
            h = look.hit(p + Z_ * .5, -Z_, .8)
            if not h or h[0].z < z - .05:
                until = next((u for u in np.arange(t, far, .01) if (q := look.hit(Vector((*(mid + A * s + N * float(u)).xy, z + .5)), -Z_, .8)) and q[0].z > z - .05), None)
                if until and until - t < .025:
                    continue                     # the slit that a lift needs
                wrong(f"{d['id']}: a hole in the floor {t:+.2f}{f' to {until:+.2f}' if until else ''} m from its middle, {s:+.1f} m to the side")
                break
            if last is not None and abs(h[0].z - last) > .02:
                wrong(f"{d['id']}: a step of {(h[0].z - last) * 100:+.1f} cm {t:+.2f} m from its middle, onto {h[1]}")
                break
            last = h[0].z
    goals.setdefault(other if other in ROOM else None, []).append((d["id"], mid + N * 1.1 if other in rooms else mid))
for r, ways in goals.items():
    if r:
        if not any(reached(p.x, p.y, p.z, .3) for _, p in ways):
            wrong(f"{r} can't be reached")
for x, y, g, s in list(steps.values()):
    if climbing(x, y) and abs(s) < .2:
        continue
    h = [c["id"] for c in HALL.values() if c["kind"] == "hallway" and abs(FLOOR[c["deck"]] - g) < .5 and any(a <= x <= b and q <= y <= w for a, b, q, w in tiles(c["outline"]))]
    if h:
        wrong(f"{h[0]}: a step of {s * 100:+.0f} cm at ({x:.1f}, {y:.1f})")

# ================================================================ nobody sees out through a crack
out_ = defaultdict(list)
for n, ((i, j, _), z) in enumerate(been.items()):
    if n % 17:
        continue
    p = Vector((i * CELL, j * CELL, z + 1.6))
    for a in range(12):
        for e in (-.5, 0, .5):
            q = a * math.pi / 6 + n
            d = Vector((math.cos(q), math.sin(q), e))
            if not closed.hit(p, d):
                h = next((c["id"] for c in HALL.values() if any(x0 <= p.x <= x1 and y0 <= p.y <= y1 for x0, x1, y0, y1 in tiles(c["outline"])) and abs(FLOOR.get(c.get("deck"), z) - z) < .5), None)
                h = h or next((r for r in rooms if any(x0 + .3 <= p.x <= x1 - .3 and y0 + .3 <= p.y <= y1 - .3 for x0, x1, y0, y1 in tiles(ROOM[r]["outline"]))), None)
                if not h:                        # in the doorway of a room that isn't built
                    continue
                out_[h].append((round(p.x, 1), round(p.y, 1), [round(v, 2) for v in d]))
for h, where in out_.items():
    wrong(f"{h}: {len(where)} looks lead out of the ship, for example from {where[0]}")

# ================================================================ crouching through a small docking port
CROUCH, UPRIGHT, STEP = 1.30, TALL, .22


def through(q, soup, far):
    """Goes from the lobby, one meter inside the wall, straight on to the collar. Returns what is in the way, or None."""
    a = Vector((*q["at"], FLOOR[q["deck"]]))
    d = Vector((far.x - a.x, far.y - a.y, 0)).normalized()
    z, t, end = a.z, -1.0, (far - a).dot(d) - .02
    while t < end:
        p = a + d * t
        under_ = []                              # what each part of a foot stands on, which bridges a narrow joint
        for s in (0, -WIDE * .45, WIDE * .45):
            hit = [soup.tree.ray_cast(Vector((p.x + d.x * f + d.y * s + .003, p.y + d.y * f - d.x * s + .005, z + .5)), Vector((0, 0, -1)), 1.0)[0] for f in (-.08, 0, .08)]
            if any(hit):
                under_.append(max((h for h in hit if h), key=lambda h: h.z))
        if len(under_) < 3:
            return f"no floor {t:.1f} m from the lobby's wall"
        high = max(abs(h.z - z) for h in under_)
        if high > STEP:
            return f"a step of {high * 100:.0f} cm {t:.1f} m from the lobby's wall"
        z = under_[0].z
        up = UPRIGHT if t < -.6 else CROUCH      # in the lobby there must be room to stand up; on stairs the legs bend, so the body starts two steps up
        reach = min(WIDE / 2, max(.02, end - t))                                # not past the collar's face: what comes there is the other ship's
        person = [(p.x + d.y * s * WIDE / 2 + d.x * f * reach, p.y - d.x * s * WIDE / 2 + d.y * f * reach, z + k) for k in (2 * STEP, up) for s, f in ((-1, 0), (-.7, -.7), (0, -1), (.7, -.7), (1, 0), (.7, .7), (0, 1), (-.7, .7))]
        sides = [[k, (k + 1) % 8, 8 + (k + 1) % 8, 8 + k] for k in range(8)] + [list(range(8))[::-1], list(range(8, 16))]
        on = {soup.of[i] for i, _ in soup.tree.overlap(BVHTree.FromPolygons(person, sides))}
        if on:
            return f"{', '.join(sorted(on))} in the way {t:.1f} m from the lobby's wall, for a person {up:.1f} m tall"
        t += .05


long_ways = [q for q in PLAN.get("ports", []) if "gangway" in q]
if long_ways:
    try:
        for end in (False, True):
            for q in long_ways:
                pose(hull, q["id"] + "_Extend", end)
            bpy.context.view_layer.update()
            soup = Soup()
            for o in hull + halls:
                if o.type == "MESH" and plain(o).startswith("Collision") and not under(o, lambda n: n.startswith(("PortHatch", "PortCover"))):      # the doors are open
                    soup.add(o)
            soup.done()
            for q in long_ways:
                far = next(o for o in hull if plain(o) == q["id"]).matrix_world.translation
                bad = through(q, soup, far)
                state = f"{q['id']} {'extended' if end else 'pulled in'}"
                if bad:
                    wrong(f"{state}: nobody gets through: {bad}")
                else:
                    print(f"PORT {state}: a crouching person gets from the lobby to the collar, {(Vector((far.x, far.y)) - Vector(q['at'])).length:.1f} m", flush=True)
    except Exception as e:                       # a fault here mustn't hide what the walk found
        wrong(f"the docking ports couldn't be tested: {type(e).__name__}: {e}")

for n in notes:
    print("NOTE", n)
built = [r for r in ROOM if r in rooms]
print(f"ROOMS {len([r for r in ROOM if any(reached(p.x, p.y, p.z, .3) for _, p in goals.get(r, []))])} of {len(ROOM)} reached; with a model: {', '.join(built)}; the others up to their doors")
print("PASS: a person can walk from every room to every other" if not problems else f"{len(problems)} things to put right")
sys.exit(bool(problems))
