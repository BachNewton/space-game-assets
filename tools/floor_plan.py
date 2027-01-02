"""Checks the floor plan of a ship or a station inside its real hull and draws it. The rules are in interior-standard.md.

    python tools/floor_plan.py <ship folder>            check and draw floor-plans/<ship folder>.png
    python tools/floor_plan.py <station>                the same for a station, such as open_door. Add --model <file.glb> to try another hull
    python tools/floor_plan.py <ship folder> --plan <new.json> --model <new.glb>     a layout that isn't in floor-plans/ yet, with its hull. Draws beside the plan
    python tools/floor_plan.py <ship folder> --rooms    list where finished rooms, doors, airlocks and bays already are

Blender measures against the hull (through run_blender.py), then ordinary Python checks the rest and draws.
"""
import json
import math
import os
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KINDS = "bridge briefing engine medical commons crew_quarters officer_quarters cargo airlock security science_lab transporter".split()
STATION = "arrivals transporter cargo promenade control meeting medical airlock security guest_quarters".split()       # and one of its own, kind other
SKIP = ("collision", "shield", "trigger", "beam", "fx_", "grab", "hologram", "torpedo",
        "view_", "_inside", "scanner_", "bulkhead_", "blastdoor_", "porthatch_", "_light_")       # not solid hull, or a stand-in for a room, or a part that moves inside one or out of the way
UPRIGHT = 1.8                                                              # meters over its floor that a room's outline has to be clear; higher up its walls may lean in
# room files made before each carried a Ship_Origin marker: where they stand in the ship
AT = {"borrowed-fortune": {"engine_room": (10.15, 14.1, -3.5), "medical_bay": (10.15, -9.85, -3.5)},
      "compound-interest": {"engine_room": (0, 0, 2.2), "medical_bay": (14.55, -.1, -2.95)},
      "open-horizon": {"engine_room": (0, 37.5, -.4), "medical_bay": (0, -21.5, 2.2)},
      "second-memory": {"engine_room": (0, 43.5, -3.5), "medical_bay": (-1.1, -48.6, 7.1)},
      "standing-order": {"engine_room": (0, 62, -6), "medical_bay": (0, 32, 0)}}


def volumes(plan):
    """Every room and connector as id, outline, bottom and top."""
    floors = {d["id"]: d["floor"] for d in plan["decks"]}
    for r in plan["rooms"] + plan["connectors"]:
        if "stops" in r:
            z = [floors[s] for s in r["stops"]]
            low, high = min(z), max(z) + r["height"]
        elif "slope" in r:
            z = [q[2] for q in r["slope"]]
            low, high = min(z), max(z) + r["height"]
        else:
            low = r.get("floor", floors[r["deck"]])
            high = low + r["height"]
        yield r, np.array(r["outline"], float), low, high


def frames(plan):
    """For every deck, the axes of its plan in the ship: x, y (aft) and z (up). A deck with a `ground` takes its up from that part of `gravity`."""
    ax = plan.get("axes", {"x": [1, 0, 0], "y": [0, 1, 0], "z": [0, 0, 1]})
    down = {g["id"]: g["down"] for g in plan.get("gravity", []) if "down" in g}
    out = {}
    for d in plan["decks"]:
        if "ground" in d:
            z = -np.array(down[d["ground"]], float)
            z /= np.linalg.norm(z)
            out[d["id"]] = np.array([np.cross(ax["y"], z), ax["y"], z], float)
        else:
            out[d["id"]] = np.array([ax["x"], ax["y"], ax["z"]], float)
    return out


def deck_of(r):
    return r["deck"] if "deck" in r else r["stops"][0]


def rise(r, P, low):
    """How far the floor lies above the room's lowest point: 0, except in a hallway that slopes."""
    if "slope" not in r:
        return np.zeros(len(P))
    a, b = np.array(r["slope"], float)
    t = np.clip((P[:, :2] - a[:2]) @ (b - a)[:2] / ((b - a)[:2] @ (b - a)[:2]), 0, 1)
    return a[2] + t * (b[2] - a[2]) - low


def inside(P, poly):
    """Which points lie in the outline."""
    x, y = P[:, 0], P[:, 1]
    hit = np.zeros(len(P), bool)
    for (x1, y1), (x2, y2) in zip(poly, np.roll(poly, -1, axis=0)):
        if y1 != y2:
            hit ^= ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1)
    return hit


def edge_distance(P, poly):
    """Distance from each point to the outline's nearest wall."""
    best = np.full(len(P), np.inf)
    for a, b in zip(poly, np.roll(poly, -1, axis=0)):
        t = np.clip(((P - a) @ (b - a)) / max((b - a) @ (b - a), 1e-9), 0, 1)
        best = np.minimum(best, np.linalg.norm(P - (a + t[:, None] * (b - a)), axis=1))
    return best


def core(poly):
    """The place in the outline that is farthest from its walls."""
    P = grid(poly, .25)
    P = P[inside(P, poly)]
    return P[edge_distance(P, poly).argmax()]


def grid(poly, step):
    lo, hi = poly.min(0), poly.max(0)
    X, Y = np.meshgrid(np.arange(lo[0] + step / 2, hi[0], step), np.arange(lo[1] + step / 2, hi[1], step))
    return np.stack([X.ravel(), Y.ravel()], 1)


# ================================================================ inside Blender
def measure(ship, task, out, model=""):
    import bpy
    from mathutils import Matrix, Vector
    from mathutils.bvhtree import BVHTree
    name = ship.replace("-", "_")
    rng = np.random.default_rng(1)

    def load(path):
        old = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=path)
        new = [o for o in bpy.data.objects if o not in old]
        for o in new:
            o.animation_data_clear()
        bpy.context.view_layer.update()
        return new

    def triangles(objects, M=Matrix()):
        parts, names = [], []
        for o in objects:
            if o.type != "MESH" or any(k in o.name.lower() for k in SKIP) or any(m.type == "ARMATURE" for m in o.modifiers):
                continue
            o.data.calc_loop_triangles()
            W = np.array(M @ o.matrix_world)
            v = np.array([x.co for x in o.data.vertices]) @ W[:3, :3].T + W[:3, 3]
            t = np.array([x.vertices for x in o.data.loop_triangles], int)
            if len(t):
                parts.append(v[t])
                names += [o.name] * len(t)
        return np.concatenate(parts), np.array(names)

    path = plan_of(ship)
    plan = json.load(open(path, encoding="utf8")) if os.path.exists(path) else {}
    hull = load(model or (f"{ROOT}/{plan['ship']}/{plan['station']}.glb" if "station" in plan else f"{ROOT}/{ship}/{name}.glb"))
    if task == "rooms":
        found = {"ship_markers": {}, "rooms": {}}
        words = ("airlock_0", "bay", "dock_", "hangar", "room", "bridge", "lift", "ladder", "corridor", "escape", "deck", "hatch")
        for o in hull:
            if any(w in o.name.lower() for w in words) and not o.name.startswith(("Collision", "Escape", "Grab")):
                p = [o.matrix_world @ Vector(c) for c in o.bound_box] if o.type == "MESH" else [o.matrix_world.translation]
                found["ship_markers"][o.name] = [[round(min(q[i] for q in p), 1), round(max(q[i] for q in p), 1)] for i in range(3)]
        files = [f for f in sorted(os.listdir(f"{ROOT}/{ship}")) if f.endswith(".glb") and any(w in f for w in ("_bridge", "engine_room", "medical_bay", "airlock"))]
        for f in files:
            obs = load(f"{ROOT}/{ship}/{f}")
            origin = next((o for o in obs if o.name.startswith("Ship_Origin")), None)
            mark = next((o for o in hull if o.name == {"engine_room": "Room_Engine", "medical_bay": "Room_Medical"}.get(f[len(name) + 1:-4])), None)
            spot = AT.get(ship, {}).get(f[len(name) + 1:-4])
            M = origin.matrix_world.inverted() if origin else mark.matrix_world if mark else Matrix.Translation(spot) if spot else None
            T, N = triangles(obs, M or Matrix())
            info = dict(placed=M is not None, bounds=np.round(np.stack([T.min((0, 1)), T.max((0, 1))], 1), 2).tolist(), markers={})
            for o in obs:
                if o.name.startswith(("Door", "Entry", "BridgeDoor")) and "Frame" not in o.name:
                    info["markers"][o.name] = [round(x, 2) for x in (M or Matrix()) @ o.matrix_world.translation]
            # floor corners: the outline of what a person can stand on, from the collision floor
            for o in obs:
                if o.type == "MESH" and "collision" in o.name.lower() and "floor" in o.name.lower():
                    q = [(M or Matrix()) @ o.matrix_world @ Vector(c) for c in o.bound_box]
                    info["markers"][o.name] = [[round(min(a[i] for a in q), 2), round(max(a[i] for a in q), 2)] for i in range(3)]
            found["rooms"][f] = info
        json.dump(found, open(out, "w"))
        return

    F = frames(plan)                                                       # ship to plan, for every deck
    world, N = triangles(hull)
    kinds = {A.round(5).tobytes(): A for A in F.values()}
    solid = {}
    for key, A in kinds.items():
        t_ = world @ A.T
        solid[key] = (t_, BVHTree.FromPolygons([tuple(p) for p in t_.reshape(-1, 3)], [(i, i + 1, i + 2) for i in range(0, len(t_) * 3, 3)]))
    of = lambda deck: (F[deck], *solid[F[deck].round(5).tobytes()])        # noqa: E731
    A, T, tree = of(plan["decks"][0]["id"])
    i = np.arange(48) + .5
    z = 1 - 2 * i / 48
    rays = [Vector(d) for d in zip(np.sqrt(1 - z * z) * np.cos(i * 2.399963), np.sqrt(1 - z * z) * np.sin(i * 2.399963), z)]
    result = {"rooms": {}, "slices": {}, "ports": {}}
    for o in hull:
        if o.name.startswith("Port") and o.type == "EMPTY":                # in the axes of the deck that it opens to
            deck = next((q["deck"] for q in plan.get("ports", []) if o.name in (q["id"], q.get("around"))), plan["decks"][0]["id"])
            result["ports"][o.name] = (F[deck] @ np.array(o.matrix_world.translation)).tolist()
    for r, poly, low, high in volumes(plan):
        _, T, tree = of(deck_of(r))
        P = [p for a, b in zip(poly, np.roll(poly, -1, axis=0)) for p in a + np.linspace(0, 1, max(2, int(np.linalg.norm(b - a))), endpoint=False)[:, None] * (b - a)]
        tall = r["height"] if "slope" in r else high - low
        room = "kind" in r and r["kind"] not in ("hallway", "crawlway", "lift", "ladder", "threshold")
        ways = [np.array([(*p, z) for z in np.linspace(low + .1, low + tall - .1, max(3, min(12, int(tall / 1.5)))) for p in P])]
        if room and tall > UPRIGHT:                                        # or: the walls lean in over people's heads, and the middle has the height that the plan says
            ways.append(np.array([(*p, z) for z in (low + .1, low + UPRIGHT) for p in P] + [(*core(poly), low + tall - .1)]))
        tries = []
        for P in ways:                                                     # the better of the two counts
            P[:, 2] += rise(r, P, low)
            away = np.mean([[tree.ray_cast(Vector(p), d)[0] is None for d in rays] for p in P], axis=1)
            tries.append((len(P[away > .3]) / len(P), P[away > .3], P))
            if not len(tries[-1][1]):
                break
        _, out_of, P = min(tries, key=lambda q: q[0])
        near = ((T.min(1) < [*poly.max(0), high]) & (T.max(1) > [*poly.min(0), low])).all(1)
        cuts = {}
        if near.any() and r.get("source") != "ship":
            t, n = T[near], N[near]
            area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2
            k = rng.choice(len(t), 20000, p=area / area.sum())
            u, v = rng.random((2, 20000))
            u, v = np.where(u + v > 1, 1 - u, u), np.where(u + v > 1, 1 - v, v)
            Q = t[k, 0] + u[:, None] * (t[k, 1] - t[k, 0]) + v[:, None] * (t[k, 2] - t[k, 0])
            deep = np.minimum(np.minimum(Q[:, 2] - low - rise(r, Q, low), low + rise(r, Q, low) + tall - Q[:, 2]), np.where(inside(Q[:, :2], poly), edge_distance(Q[:, :2], poly), -1))
            if room:
                over = Q[:, 2] - low - UPRIGHT
                deep[(over > 0) & (deep < .15 + 2.2 * over)] = 0           # a wall that leans in over people's heads, with its windows and ribs
            for part in set(n[k[deep > .15]]):
                mine = (n[k] == part) & (deep > .15)
                m2 = mine.sum() / 20000 * area.sum()
                if m2 > .3:
                    cuts[part] = [round(float(m2), 1), round(float(deep[mine].max()), 2)]
        result["rooms"][r["id"]] = dict(outside=round(100 * len(out_of) / len(P), 1), where=np.round(out_of[:3], 1).tolist(), cuts=cuts)
    result["gangways"] = {}
    for q in plan.get("ports", []):                                        # a long way to a collar: how much room there is inside it, from end to end
        o = next((o for o in hull if "gangway" in q and o.name == q["gangway"]["part"]), None)
        if o:
            A, T, tree = of(q["deck"])
            B = np.array([A @ np.array(o.matrix_world @ Vector(c)) for c in o.bound_box])
            far = np.array(result["ports"][q["id"]])
            d = np.array([*(far[:2] - np.array(q["at"], float)), 0.0])
            d /= np.linalg.norm(d)
            side, t0, t1 = np.cross(d, [0, 0, 1]), (B @ d).min(), (B @ d).max() - .1       # its last centimeters reach under the closed hatch
            tall, wide = 9.0, 9.0
            for t in np.arange(t0 + .05, t1 - .05, .05):
                p = far + d * (t - far @ d)
                floors_ = [tree.ray_cast(Vector(p + side * u), Vector((0, 0, -1)), 3)[0] for u in (-.25, .003, .25)]
                roofs = [tree.ray_cast(Vector(p + side * u), Vector((0, 0, 1)), 3)[0] for u in (-.25, .003, .25)]
                if None in floors_ or None in roofs:
                    tall = 0.0                                             # a hole in it
                    break
                floor_ = max(h.z for h in floors_)
                tall = min(tall, min(h.z for h in roofs) - floor_)
                for h in (.35, .8, 1.15):
                    c = Vector((*p[:2], floor_ + h))
                    wide = min(wide, sum(tree.ray_cast(c, Vector(side * k), 9)[3] or 9 for k in (-1, 1)))
            eye = far + d * (t0 + .05 - far @ d)
            sight = [tree.ray_cast(Vector(eye + side * u + [0, 0, h]), Vector(d), t1 - t0)[3] or 9 for u in (-.2, .003, .2) for h in (-.3, .003, .3)]       # nothing may stand across it before the hatch
            result["gangways"][q["id"]] = dict(blocked=float(min(sight)) if min(sight) < t1 - t0 - .5 else 0.0, height=float(tall), width=float(wide), starts=float(t0 - np.array([*q["at"], 0]) @ d))
    A, T, tree = of(plan["decks"][0]["id"])
    if "station" in plan:                                                  # from 60 m outside to the end of each pad, in a lane as wide and high as a craft may be
        fields = [[A @ np.array(o.matrix_world @ Vector(c)) for c in o.bound_box] for o in hull if o.name.startswith("BayField_")]
        spot = {o.name: (A @ np.array(o.matrix_world.translation), -A @ np.array(o.matrix_world.to_3x3().col[1])) for o in hull if o.name.startswith(("Pad_", "BayApproach_"))}
        result["pads"] = {}
        for pad, (at, nose) in spot.items():
            way = spot.get(pad.replace("Pad", "BayApproach"))
            if not pad.startswith("Pad_") or not way or not fields:
                continue
            d = way[1] / np.linalg.norm(way[1])
            side = np.cross(d, [0, 0, 1])
            f = min(fields, key=lambda q: np.linalg.norm(np.mean(q, 0) - at))
            door, across, up = np.mean(f, 0) @ d, [p @ side for p in f], [p[2] for p in f]
            depth, part = 99, ""
            for u in np.linspace(-6.95, 6.95, 15):
                for h in np.linspace(.1, 8.95, 10):
                    p = at + side * u + np.array([0, 0, h])
                    hit = tree.ray_cast(Vector(p + d * (door - 60 - p @ d)), Vector(d), 200)
                    while hit[0] is not None and N[hit[2]].startswith(("BayField", "BayDoor")):     # a craft flies through the field, and the door is open for it
                        hit = tree.ray_cast(hit[0] + Vector(d) * .05, Vector(d), 200)
                    if hit[0] is not None and np.array(hit[0]) @ d - door < depth:
                        depth, part = float(np.array(hit[0]) @ d - door), str(N[hit[2]])
            result["pads"][pad] = dict(at=at.tolist(), width=float(max(across) - min(across)), height=float(max(up) - min(up)), clear=depth, part=part,
                                       middle=float(at @ d - door), off=float(np.linalg.norm(np.cross((at - way[0]) * [1, 1, 0], d))), nose=float(abs(nose @ [0, 0, 1])))
    for d in plan["decks"]:                                                # the hull cut at waist height, for the drawing
        h, T = d["floor"] + 1.2, of(d["id"])[1]
        s = T[(T[:, :, 2].min(1) < h) & (T[:, :, 2].max(1) > h)]
        lines = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            za, zb = s[:, a, 2], s[:, b, 2]
            t = np.where((za - h) * (zb - h) < 0, (h - za) / np.where(zb == za, 1, zb - za), np.nan)
            lines.append(s[:, a, :2] + t[:, None] * (s[:, b, :2] - s[:, a, :2]))
        L = np.stack(lines, 1)
        ok = ~np.isnan(L[:, :, 0])
        result["slices"][d["id"]] = [np.round(l[o], 2).tolist() for l, o in zip(L, ok) if o.sum() == 2]
    json.dump(result, open(out, "w"))


def in_blender(ship, task, model=""):
    out = os.path.join(tempfile.mkdtemp(), "measured.json")
    run = subprocess.run([sys.executable, os.path.join(HERE, "run_blender.py"), "--shape", os.path.abspath(__file__), "measure", ship, task, out, *([model] if model else [])], capture_output=True, text=True)
    if not os.path.exists(out):
        sys.exit(run.stdout[-3000:] + run.stderr[-2000:])
    return json.load(open(out))


# ================================================================ the rules
def bay(plan, pads, V):
    """A station's cargo bay: room for any culture's shuttlecraft to fly in and land, and a pad kept free for a guest."""
    wrong, rooms = [], [r for r in plan["rooms"] if r["kind"] == "cargo"]
    listed = {p["id"]: (p.get("for"), r["id"]) for r in rooms for p in r.get("pads", [])}
    if len(listed) < 2 or "guest" not in [f for f, _ in listed.values()]:
        wrong.append("the cargo bay needs at least two pads, one of them for a guest")
    for p, (_, room) in listed.items():
        if p not in pads:
            wrong.append(f"{p} has no marker, no BayApproach of the same number or no BayField in the model")
            continue
        m, (r, outline, low, high) = pads[p], V[room]
        if not inside(np.array([m["at"][:2]]), outline)[0] or abs(m["at"][2] - low) > .1 or m["nose"] > .1:
            wrong.append(f"{p} doesn't lie flat on the floor of {room}")
        if m["width"] < 14 or m["height"] < 9:
            wrong.append(f"the way in to {p} is {m['width']:.1f} x {m['height']:.1f} m, not 14 x 9")
        if m["clear"] < 18 or not 9 <= m["middle"] <= m["clear"] - 5:
            wrong.append(f"{p}: the lane is clear to {m['clear']:.1f} m behind the force field ({m['part']}), and the pad's middle is at {m['middle']:.1f} m; 18 m must be clear")
        if m["off"] > .3:
            wrong.append(f"{p} lies {m['off']:.1f} m beside the line of its approach")
    spots = [np.array(m["at"]) for m in pads.values()]
    if any(np.linalg.norm(a - b) < 13 for i, a in enumerate(spots) for b in spots[i + 1:]):
        wrong.append("two pads are closer together than 13 m")
    return wrong


def need_climb(plan):
    """Rooms from which nobody can be carried to the medical bay: only a ladder, a crawlway or a hatch leads there. Stairs will do."""
    bad = {r["id"] for r in plan["connectors"] if r["kind"] == "crawlway" or r["kind"] == "ladder" and not r.get("stairs")}
    rides = {r["id"]: r.get("rides_to", []) for r in plan["connectors"]}
    seen, todo = set(), [r["id"] for r in plan["rooms"] if r["kind"] == "medical"][:1]
    while todo:
        i = todo.pop()
        if i not in seen and i not in bad:
            seen.add(i)
            todo += [o for d in plan["doors"] if i in d["between"] and not d.get("hatch") for o in d["between"]] + rides.get(i, [])
    return [r["id"] for r in plan["rooms"] if r["id"] not in seen]


def need_stairs(plan):
    """Rooms cut off from the rest for a stretcher or a wheelchair: only stairs, a ladder, a crawlway or a hatch lead there. A slope of at most 1:12 is a ramp.
    The rest is the largest group of rooms that are joined without one of these."""
    R = {r["id"]: r for r in plan["rooms"] + plan["connectors"]}

    def steep(r):
        q = r.get("slope")
        return bool(q) and abs(q[1][2] - q[0][2]) * 12 > math.hypot(q[1][0] - q[0][0], q[1][1] - q[0][1]) + .01

    def group(i):
        seen, todo = set(), [i]
        while todo:
            i = todo.pop()
            if i in R and i not in seen and R[i]["kind"] not in ("ladder", "crawlway") and not steep(R[i]):
                seen.add(i)
                todo += [o for d in plan["doors"] if i in d["between"] and not d.get("hatch") for o in d["between"]] + R[i].get("rides_to", [])
        return seen
    rooms = [r["id"] for r in plan["rooms"]]
    most = max((group(i) for i in rooms), key=lambda g: sum(i in g for i in rooms))
    return [i for i in rooms if i not in most]


def check(plan, hull):
    from scipy import ndimage
    wrong, V = [], {r["id"]: (r, p, a, b) for r, p, a, b in volumes(plan)}
    if len(V) != len(plan["rooms"]) + len(plan["connectors"]):
        wrong.append("two rooms or connectors share a name")
    station = "station" in plan
    for k in STATION if station else KINDS:
        want = "Room_" + k.title()
        if not any(r["kind"] == k and r["id"].startswith(want) for r in plan["rooms"]):
            wrong.append(f"{want} is missing")
    if station and sum(r["kind"] == "other" for r in plan["rooms"]) < 1:
        wrong.append("the room that only this culture would build is missing (kind other)")
    floors = {d["id"]: d["floor"] for d in plan["decks"]}
    items, F = list(V.values()), frames(plan)
    same = lambda r, q: np.allclose(F[deck_of(r)], F[deck_of(q)])          # noqa: E731   one ground
    for i, (r, p, a, b) in enumerate(items):
        for q, o, c, d in items[i + 1:]:
            if not same(r, q):                                             # two grounds: their plans can't be laid on each other, so points of one room are looked up in the other
                G = grid(p, .4)
                G = G[inside(G, p)]
                W = np.array([(*g, z) for z in np.arange(a + .1, b, .4) for g in G]) @ F[deck_of(r)] @ F[deck_of(q)].T
                both = (W[:, 2] > c + .1) & (W[:, 2] < d - .1)
                both[both] = inside(W[both][:, :2], o)
                if both.sum() * .064 > .5:
                    wrong.append(f"{r['id']} and {q['id']} overlap by {both.sum() * .064:.1f} m3, though they stand on two grounds")
                continue
            if min(b, d) - max(a, c) > .05 and (p.min(0) < o.max(0)).all() and (o.min(0) < p.max(0)).all():
                G = grid(p, .2)
                both = inside(G, p) & inside(G, o)
                both[both] = np.minimum(edge_distance(G[both], p), edge_distance(G[both], o)) > .1
                if both.any():
                    wrong.append(f"{r['id']} and {q['id']} overlap by {both.sum() * .04:.1f} m2, near {G[both][0].round(1).tolist()}")
        if r.get("kind") == "hallway" and r["height"] < 2.2:
            wrong.append(f"{r['id']} is under 2.2 m high")
        if r.get("kind") == "crawlway" and r["height"] < 1.3:
            wrong.append(f"{r['id']} is under 1.3 m high")
    links = {i: {} for i in V}
    for d in plan["doors"]:
        at, w, z = np.array([d["at"]], float), d.get("width", 1.2), d.get("floor", floors[d["deck"]])
        for i in d["between"]:
            if i not in V:
                wrong.append(f"{d['id']} leads to {i}, which doesn't exist")
                break
            r, p, low, high = V[i]
            if d.get("hatch"):                                             # a way up through a floor: it lies inside both outlines
                if not inside(at, p)[0]:
                    wrong.append(f"{d['id']} is a hatch and lies outside {i}")
                continue
            if edge_distance(at, p)[0] > .4:
                wrong.append(f"{d['id']} is {edge_distance(at, p)[0]:.1f} m from the wall of {i}")
            else:                                                          # room for the whole door on one straight wall
                fits = False
                for a, b in zip(p, np.roll(p, -1, axis=0)):
                    n = np.linalg.norm(b - a)
                    t = (at[0] - a) @ (b - a) / n if n else -1
                    if n and w / 2 - .02 <= t <= n - w / 2 + .02 and np.linalg.norm(a + t * (b - a) / n - at[0]) <= .4:
                        fits = True
                if not fits:
                    wrong.append(f"{d['id']} is wider than the piece of wall it sits on in {i}")
            up = rise(r, at, low)[0]
            if z < low + up - .05 or z + d.get("height", 2.2) > (low + up + r["height"] if "slope" in r else high) + .05:
                wrong.append(f"{d['id']} is at the wrong height for {i}")
            if "stops" in r and d["deck"] not in r["stops"]:
                wrong.append(f"{d['id']} opens onto {i} at a deck where it doesn't stop")
        else:
            a, b = d["between"]
            links[a][b] = links[b][a] = d
            if not same(V[a][0], V[b][0]):
                wrong.append(f"{d['id']} joins two grounds. Only a threshold does that, by rides_to")
            elif d.get("hatch") and not -.05 <= max(V[a][2], V[b][2]) - min(V[a][3], V[b][3]) <= 2:
                wrong.append(f"{d['id']} is a hatch, but {a} and {b} don't lie over each other with at most 2 m between them")
    for r in plan["connectors"]:                                           # a threshold: a closed cabin that goes from one ground to the next, and stands the same way at each
        for o in r.get("rides_to", []):
            if o not in V or r["id"] not in V[o][0].get("rides_to", []):
                wrong.append(f"{r['id']} rides to {o}, which doesn't ride back")
            elif not np.allclose(r["outline"], V[o][0]["outline"]) or r["height"] != V[o][0]["height"]:
                wrong.append(f"{r['id']} and {o} aren't the same cabin")
            else:
                links[r["id"]][o] = {"at": None}

    used = {F[d].round(5).tobytes() for d in F}
    if len(used) > 1 and not any("rides_to" in r for r in plan["connectors"]):
        wrong.append("the ship has more than one ground and no threshold between them")

    def reached(without=()):
        seen, todo = set(), [plan["rooms"][0]["id"]]
        while todo:
            i = todo.pop()
            if i not in seen and V[i][0].get("kind") not in without:
                seen.add(i)
                todo += links[i]
        return seen
    for r in plan["rooms"]:
        if r["id"] not in reached():
            wrong.append(f"{r['id']} can't be reached")
        elif r["id"] not in reached(("lift",)):
            wrong.append(f"{r['id']} can't be reached without a lift")
        elif r["id"] not in reached(("crawlway",)):
            wrong.append(f"{r['id']} can't be reached without a crawlway, which is for emergencies")
    if plan.get("carry"):
        wrong += [f"nobody can be carried from {i} to the medical bay, and the plan promises carry" for i in need_climb(plan)]
    if plan.get("step_free"):
        wrong += [f"{i} can't be reached on a stretcher or in a wheelchair, and the plan promises step_free" for i in need_stairs(plan)]
    bridge, briefing = "Room_Bridge", "Room_Briefing"
    if bridge in V and briefing in V and briefing not in links[bridge]:
        walk = [np.linalg.norm(np.subtract(links[bridge][h]["at"], links[briefing][h]["at"])) for h in links[bridge] if h in links[briefing] and V[h][0]["kind"] == "hallway"]
        if not walk or min(walk) > 15:
            wrong.append("Room_Briefing isn't next to the bridge: join them by a door, or one hallway with at most 15 m between the doors")

    def through_halls(start):
        """Every room that can be reached from here without crossing another one."""
        onward, todo = set(), [start]
        while todo:
            i = todo.pop()
            if i not in onward:
                onward.add(i)
                if i == start or V[i][0]["kind"] in ("hallway", "lift", "ladder"):
                    todo += links[i]
        return onward
    lead = {}                                                              # from each docking port, through connecting pieces only
    for q in plan.get("ports", []):
        i, z, at = q["opens_to"], q.get("floor", floors[q["deck"]]), np.array([q["at"]], float)
        marker = q.get("around", q["id"])                                  # a planned port is built around one that exists
        if i not in V or marker not in hull["ports"]:
            wrong.append(f"{q['id']} opens to {i}: one of them doesn't exist")
            continue
        r, p, low, high = V[i]
        m = np.array(hull["ports"][marker])
        if edge_distance(at, p)[0] > .4 or not low - .05 <= z <= high - 1.6:
            wrong.append(f"{q['id']} doesn't touch the wall of {i}")
        own = next((o for o in plan["ports"] if o["id"] == q.get("around")), q)           # a larger port round a small one is passed by the same gangway
        way, far = own.get("gangway"), np.linalg.norm(m[:2] - at[0])
        if way:                                                            # a longer way, which people cross crouching (1.3 m tall, 0.6 m wide): docking-standard.md
            g = hull["gangways"].get(own["id"])
            if not way.get("reason") or far > way["length"] + .1:
                wrong.append(f"{q['id']}: its gangway needs a reason and its real length, {far:.1f} m")
            if not g:
                wrong.append(f"{q['id']}: the ship has no part {way['part']}")
            elif g["blocked"]:
                wrong.append(f"{q['id']}: something stands across its gangway {g['blocked']:.1f} m from its inner end")
            elif g["height"] < 1.3 or g["width"] < .6 or g["starts"] > 1.5:
                wrong.append(f"{q['id']}: its gangway is {g['height']:.2f} m high and {g['width']:.2f} m wide inside and starts {g['starts']:.1f} m from the wall (at least 1.3 and 0.6, at most 1.5)")
            if high - z < 1.9:
                wrong.append(f"{q['id']}: nobody can stand upright in {i}, where the gangway ends")
        if far > 4 and not way or not .5 <= m[2] - z <= 1.6:               # the collar's tunnel, pulled in, is at most 4 m long
            wrong.append(f"{q['id']} opens {np.linalg.norm(m[:2] - at[0]):.1f} m from its collar, whose middle is {m[2] - z:.1f} m above the floor (at most 4 m, and 0.5 to 1.6 m)")
        lead[q["id"]] = through_halls(i) if V[i][0]["kind"] in ("hallway", "lift", "ladder") else {i}
    if station:
        wrong += [f"{q} doesn't lead to Room_Arrivals without crossing another room" for q, way in lead.items() if "Room_Arrivals" not in way]
        if not lead:
            wrong.append("no docking port opens into the station")
        wrong += [f"{i} doesn't lead to Room_Promenade without crossing another room" for i in V
                  if V[i][0]["kind"] in ("arrivals", "transporter", "cargo", "airlock") and "Room_Promenade" not in through_halls(i)]
        wrong += bay(plan, hull["pads"], V)
    elif not any("Room_Transporter" in way for way in lead.values()):
        wrong.append("no docking port leads to Room_Transporter without crossing another room")
    for r, p, a, b in items:                                               # 1.2 m wide all the way between its doors
        if r.get("kind") in ("hallway", "crawlway"):
            need = 1.2 if r["kind"] == "hallway" else .8
            lo, step = p.min(0) - .5, .1
            n = np.ceil((p.max(0) + .5 - lo) / step).astype(int)
            C = np.stack(np.meshgrid(*(np.arange(k) for k in n), indexing="ij"), -1).reshape(-1, 2) * step + lo + step / 2
            wide = ndimage.distance_transform_edt(inside(C, p).reshape(n)) * step >= need / 2 - .02
            zones, _ = ndimage.label(wide, np.ones((3, 3)))
            W, Z = C[zones.ravel() > 0], zones.ravel()[zones.ravel() > 0]
            seen = set()
            for d in [*links[r["id"]].values(), *(q for q in plan.get("ports", []) if q["opens_to"] == r["id"])]:
                gap = np.linalg.norm(W - d["at"], axis=1) if len(W) else np.array([9])
                seen.add(int(Z[gap.argmin()]) if gap.min() < 1.1 else -1)
            if len(seen) > 1 or -1 in seen:
                wrong.append(f"{r['id']} is narrower than {need} m somewhere between its doors")
    listed = {(c["part"], c["room"]) for c in plan.get("hull_changes", [])}
    for i, m in hull["rooms"].items():
        if m["outside"] > (25 if V[i][0].get("kind") == "bridge" else 0 if V[i][0].get("source") != "ship" else 100):
            wrong.append(f"{i} sticks out of the hull: {m['outside']}% of its walls, for example at {m['where']}")
        for part, (m2, deep) in m["cuts"].items():
            if (part, i) not in listed:
                wrong.append(f"hull part {part} cuts {deep} m into {i} ({m2} m2) and isn't in hull_changes")
    return wrong


COLORS = dict(bridge="#4f7cac", briefing="#7fa6cc", engine="#d9822b", medical="#4fa38a", commons="#d8b24a", crew_quarters="#8f7ab8", officer_quarters="#b39ad6",
              cargo="#9b8468", airlock="#5fb3c9", security="#b5554d", science_lab="#6fae5c", transporter="#cf78a8", arrivals="#7fa6cc", promenade="#d8b24a", control="#4f7cac", meeting="#6fae5c", guest_quarters="#b39ad6", hallway="#e4e6ea", lift="#59626f", ladder="#8d97a5", threshold="#e9a13b", crawlway="#c9b9a4", other="#b8bcc4")


def draw(plan, hull, path):
    """Each deck beside the next, bow at the top, inside the cut hull."""
    from PIL import Image, ImageDraw, ImageFont
    font = lambda s: ImageFont.truetype("segoeui.ttf", s)                  # noqa: E731
    pts = np.array([p for l in hull["slices"].values() for s in l for p in s] + [p for r in plan["rooms"] + plan["connectors"] for p in r["outline"]])
    lo, hi = pts.min(0) - 2, pts.max(0) + 2
    decks = sorted(plan["decks"], key=lambda d: (d.get("ground", ""), -d["floor"]))
    s = min(1900 / (hi[1] - lo[1]), 4200 / ((hi[0] - lo[0]) * len(decks)))
    w, h = int((hi[0] - lo[0]) * s), int((hi[1] - lo[1]) * s)
    w = max(w, 420)
    im = Image.new("RGB", (w * len(decks) + 40, h + 170), "#ffffff")
    g = ImageDraw.Draw(im)
    g.text((24, 14), plan.get("station", plan["ship"]).replace("-", " ").replace("_", " ").title(), fill="#1c222b", font=font(40))
    grounds = {d["id"]: d.get("ground") for d in decks}
    for i, d in enumerate(decks):
        mid = 20 + i * w + w / 2
        at = lambda p: (mid - (p[0] - (lo[0] + hi[0]) / 2) * s, 140 + (p[1] - lo[1]) * s)     # noqa: E731,B023  port is left, seen from above
        title = f"{d['ground'].replace('_', ' ') + ': ' if 'ground' in d else ''}{d['name']}  ({d['floor']:+.1f} m)"
        size = next((n for n in range(26, 11, -1) if g.textlength(title, font=font(n)) < w - 16), 12)
        g.text((20 + i * w + 8, 74), title, fill="#1c222b", font=font(size))
        for a, b in hull["slices"][d["id"]]:
            g.line([at(a), at(b)], fill="#a3abb8", width=1)
        shown = [(r, p) for r, p, a, b in volumes(plan) if d["id"] in r.get("stops", [r.get("deck")]) or ("stops" in r and grounds.get(r["stops"][0]) == d.get("ground") and a < d["floor"] < b)]
        for r, p, a, b in volumes(plan):                                   # the upper part of a tall room from a lower deck, or the reverse
            if "stops" not in r and r["deck"] != d["id"] and grounds.get(r["deck"]) == d.get("ground") and a < d["floor"] + 1.2 < b:
                g.polygon([at(q) for q in p], fill="#f1f2f4", outline="#8d97a5")
                g.text(at((p.min(0) + p.max(0)) / 2), "open to\n" + r["id"].replace("Room_", "").replace("_", " "), fill="#59626f", font=font(14), anchor="mm", align="center")
        for r, p in shown:
            g.polygon([at(q) for q in p], fill=COLORS.get(r["kind"], "#b8bcc4"), outline="#1c222b", width=2)
        for q in plan["doors"]:
            if q["deck"] == d["id"]:
                x, y = at(q["at"])
                g.ellipse([x - 5, y - 5, x + 5, y + 5], fill="#ffffff", outline="#1c222b", width=2)
        for q in plan.get("ports", []):
            if q["deck"] == d["id"]:
                x, y = at(q["at"])
                g.rectangle([x - 7, y - 7, x + 7, y + 7], fill="#e0483e", outline="#1c222b", width=2)
                g.text((x, y - 18), q["id"].replace("_", " "), fill="#a32a22", font=font(15), anchor="mm", stroke_width=2, stroke_fill="#ffffff")
        taken, drawn = [], [[at(q) for q in p] for _, p in shown]
        for q in plan["doors"]:
            if q["deck"] == d["id"]:
                x, y = at(q["at"])
                taken.append((x - 6, y - 6, x + 6, y + 6))
        for q in plan.get("ports", []):
            if q["deck"] == d["id"]:
                x, y = at(q["at"])
                taken.append((x - 32, y - 28, x + 32, y + 8))
        free = lambda b: all(b[2] < o[0] or b[0] > o[2] or b[3] < o[1] or b[1] > o[3] for o in taken)     # noqa: E731,B023
        for (r, _), poly in sorted(zip(shown, drawn), key=lambda q: (not q[0][0]["id"].startswith("Room_"), q[0][0]["id"])):
            words, P = r["id"].replace("Room_", "").split("_"), np.array(poly)
            cuts = [" ".join(words)] + [" ".join(words[:c]) + "\n" + " ".join(words[c:]) for c in range(1, len(words))]
            G = grid(P, max(4, min(np.ptp(P, 0)) / 14))
            G = G[inside(G, P)]
            G = G[np.argsort(np.round(-edge_distance(G, P) / 12) * 50 + np.linalg.norm(G - P.mean(0), axis=1) * .1)][:400] if len(G) else G
            spot = None
            for size in range(22 if r["id"].startswith("Room_") else 14, 10, -1):         # as large as fits inside, on one line or two
                for text in cuts:
                    bw, bh = (v / 2 + 2 for v in (g.multiline_textbbox((0, 0), text, font=font(size))[2], size * 1.25 * text.count("\n") + size * 1.25))
                    for x, y in G:
                        b = (x - bw, y - bh, x + bw, y + bh)
                        if free(b) and inside(np.array([(b[0], b[1]), (b[2], b[1]), (b[0], b[3]), (b[2], b[3]), (x, b[1]), (x, b[3])]), P).all():
                            spot = (x, y, text, size, b)
                            break
                    if spot:
                        break
                if spot:
                    break
            if not spot:                                                   # too small: the name stands beside the plan, with a line to it
                c, size, text = P.mean(0), 12, " ".join(words)
                bw, bh = g.textlength(text, font=font(size)) / 2 + 2, size * .7
                places = [(sx * (reach + bw), dy) for reach in range(10, 260, 10) for dy in range(-90, 91, 15) for sx in (1, -1)]
                for dx, dy in sorted(places, key=lambda q: math.hypot(*q)):
                    x, y = c[0] + dx, c[1] + dy
                    b = (x - bw, y - bh, x + bw, y + bh)
                    E = np.array([(b[0] + (b[2] - b[0]) * u, b[1] + (b[3] - b[1]) * v) for u in (0, .25, .5, .75, 1) for v in (0, .5, 1)])
                    if free(b) and 20 + i * w < b[0] and b[2] < 20 + (i + 1) * w and not any(inside(E, np.array(o)).any() for o in drawn):
                        g.line([tuple(c), (b[0] if dx > 0 else b[2], y)], fill="#59626f", width=1)
                        spot = (x, y, text, size, b)
                        break
                spot = spot or (*c, text, 11, (c[0], c[1], c[0], c[1]))
            x, y, text, size, b = spot
            taken.append(b)
            g.multiline_text((x, y), text, fill="#10141a", font=font(size), anchor="mm", align="center", stroke_width=2, stroke_fill="#ffffff")
    bar = 10 * s
    g.line([(24, h + 156), (24 + bar, h + 156)], fill="#1c222b", width=4)
    g.text((34 + bar, h + 142), "10 m", fill="#1c222b", font=font(20))
    im.save(path)


def plan_of(ship):
    """Where the layout lies. The Blender run that measures inherits the answer."""
    return os.environ.get("FLOOR_PLAN") or f"{ROOT}/floor-plans/{ship}.json"


if __name__ == "__main__":
    if "measure" in sys.argv:
        measure(*sys.argv[sys.argv.index("measure") + 1:][:4])
        sys.exit()
    model = os.path.abspath(sys.argv[sys.argv.index("--model") + 1]) if "--model" in sys.argv else ""
    ship = sys.argv[1].strip("/\\")
    if "--rooms" in sys.argv:
        found = in_blender(ship, "rooms")
        for part, rows in found["ship_markers"].items():
            print(part, rows)
        for f, r in found["rooms"].items():
            print(f"\n{f}: {'in ship axes' if r['placed'] else 'NO POSITION, own axes'}, x y z from-to {r['bounds']}")
            for m, p in r["markers"].items():
                print("  ", m, p)
        sys.exit()
    if "--plan" in sys.argv:
        os.environ["FLOOR_PLAN"] = os.path.abspath(sys.argv[sys.argv.index("--plan") + 1])
    plan = json.load(open(plan_of(ship), encoding="utf8"))
    measured = in_blender(ship, "check", model)
    draw(plan, measured, plan_of(ship)[:-5] + ".png")
    problems = check(plan, measured)
    if need_stairs(plan) and not plan.get("step_free"):
        print(f"note: only by stairs or a ladder, so not on a stretcher or in a wheelchair: {', '.join(need_stairs(plan))}")
    print("\n".join(problems) or f"{ship}: every room fits, connects and is named to the standard")
    sys.exit(bool(problems))
