"""Checks a ship's floor plan inside its real hull and draws it. The rules are in interior-standard.md.

    python tools/floor_plan.py <ship folder>            check and draw floor-plans/<ship folder>.png
    python tools/floor_plan.py <ship folder> --rooms    list where finished rooms, doors, airlocks and bays already are

Blender measures against the hull (through run_blender.py), then ordinary Python checks the rest and draws.
"""
import json
import os
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KINDS = "bridge briefing engine medical commons crew_quarters officer_quarters cargo airlock security science_lab transporter".split()
SKIP = ("collision", "shield", "trigger", "beam", "fx_", "grab", "hologram", "torpedo")       # not solid hull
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


def grid(poly, step):
    lo, hi = poly.min(0), poly.max(0)
    X, Y = np.meshgrid(np.arange(lo[0] + step / 2, hi[0], step), np.arange(lo[1] + step / 2, hi[1], step))
    return np.stack([X.ravel(), Y.ravel()], 1)


# ================================================================ inside Blender
def measure(ship, task, out):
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

    hull = load(f"{ROOT}/{ship}/{name}.glb")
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

    plan = json.load(open(f"{ROOT}/floor-plans/{ship}.json", encoding="utf8"))
    ax = plan.get("axes", {"x": [1, 0, 0], "y": [0, 1, 0], "z": [0, 0, 1]})
    A = np.array([ax["x"], ax["y"], ax["z"]], float)                       # ship to plan
    T, N = triangles(hull)
    T = T @ A.T
    tree = BVHTree.FromPolygons([tuple(p) for p in T.reshape(-1, 3)], [(i, i + 1, i + 2) for i in range(0, len(T) * 3, 3)])
    i = np.arange(48) + .5
    z = 1 - 2 * i / 48
    rays = [Vector(d) for d in zip(np.sqrt(1 - z * z) * np.cos(i * 2.399963), np.sqrt(1 - z * z) * np.sin(i * 2.399963), z)]
    result = {"rooms": {}, "slices": {}, "ports": {o.name: (A @ np.array(o.matrix_world.translation)).tolist() for o in hull if o.name.startswith("Port") and o.type == "EMPTY"}}
    for r, poly, low, high in volumes(plan):
        P = [p for a, b in zip(poly, np.roll(poly, -1, axis=0)) for p in a + np.linspace(0, 1, max(2, int(np.linalg.norm(b - a))), endpoint=False)[:, None] * (b - a)]
        tall = r["height"] if "slope" in r else high - low
        P = np.array([(*p, z) for z in np.linspace(low + .1, low + tall - .1, max(3, min(12, int(tall / 1.5)))) for p in P])
        P[:, 2] += rise(r, P, low)
        away = np.mean([[tree.ray_cast(Vector(p), d)[0] is None for d in rays] for p in P], axis=1)
        out_of = P[away > .3]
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
            for part in set(n[k[deep > .15]]):
                mine = (n[k] == part) & (deep > .15)
                m2 = mine.sum() / 20000 * area.sum()
                if m2 > .3:
                    cuts[part] = [round(float(m2), 1), round(float(deep[mine].max()), 2)]
        result["rooms"][r["id"]] = dict(outside=round(100 * len(out_of) / len(P), 1), where=np.round(out_of[:3], 1).tolist(), cuts=cuts)
    for d in plan["decks"]:                                                # the hull cut at waist height, for the drawing
        h = d["floor"] + 1.2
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


def in_blender(ship, task):
    out = os.path.join(tempfile.mkdtemp(), "measured.json")
    run = subprocess.run([sys.executable, os.path.join(HERE, "run_blender.py"), os.path.abspath(__file__), "measure", ship, task, out], capture_output=True, text=True)
    if not os.path.exists(out):
        sys.exit(run.stdout[-3000:] + run.stderr[-2000:])
    return json.load(open(out))


# ================================================================ the rules
def check(plan, hull):
    from scipy import ndimage
    wrong, V = [], {r["id"]: (r, p, a, b) for r, p, a, b in volumes(plan)}
    if len(V) != len(plan["rooms"]) + len(plan["connectors"]):
        wrong.append("two rooms or connectors share a name")
    for k in KINDS:
        want = "Room_" + k.title()
        if not any(r["kind"] == k and r["id"].startswith(want) for r in plan["rooms"]):
            wrong.append(f"{want} is missing")
    floors = {d["id"]: d["floor"] for d in plan["decks"]}
    items = list(V.values())
    for i, (r, p, a, b) in enumerate(items):
        for q, o, c, d in items[i + 1:]:
            if min(b, d) - max(a, c) > .05 and (p.min(0) < o.max(0)).all() and (o.min(0) < p.max(0)).all():
                G = grid(p, .2)
                both = inside(G, p) & inside(G, o)
                both[both] = np.minimum(edge_distance(G[both], p), edge_distance(G[both], o)) > .1
                if both.any():
                    wrong.append(f"{r['id']} and {q['id']} overlap by {both.sum() * .04:.1f} m2, near {G[both][0].round(1).tolist()}")
        if r.get("kind") == "hallway" and r["height"] < 2.2:
            wrong.append(f"{r['id']} is under 2.2 m high")
    links = {i: {} for i in V}
    for d in plan["doors"]:
        at, w, z = np.array([d["at"]], float), d.get("width", 1.2), d.get("floor", floors[d["deck"]])
        for i in d["between"]:
            if i not in V:
                wrong.append(f"{d['id']} leads to {i}, which doesn't exist")
                break
            r, p, low, high = V[i]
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
    bridge, briefing = "Room_Bridge", "Room_Briefing"
    if bridge in V and briefing in V and briefing not in links[bridge]:
        walk = [np.linalg.norm(np.subtract(links[bridge][h]["at"], links[briefing][h]["at"])) for h in links[bridge] if h in links[briefing] and V[h][0]["kind"] == "hallway"]
        if not walk or min(walk) > 15:
            wrong.append("Room_Briefing isn't next to the bridge: join them by a door, or one hallway with at most 15 m between the doors")
    onward, todo = set(), []                                               # from the docking ports, through connecting pieces only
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
        if np.linalg.norm(m[:2] - at[0]) > 4 or not .5 <= m[2] - z <= 1.6:   # the collar's tunnel, pulled in, is at most 4 m long
            wrong.append(f"{q['id']} opens {np.linalg.norm(m[:2] - at[0]):.1f} m from its collar, whose middle is {m[2] - z:.1f} m above the floor (at most 4 m, and 0.5 to 1.6 m)")
        todo.append(i)
    while todo:
        i = todo.pop()
        if i not in onward:
            onward.add(i)
            if V[i][0]["kind"] in ("hallway", "lift", "ladder"):
                todo += links[i]
    if "Room_Transporter" not in onward:
        wrong.append("no docking port leads to Room_Transporter without crossing another room")
    for r, p, a, b in items:                                               # 1.2 m wide all the way between its doors
        if r.get("kind") == "hallway":
            lo, step = p.min(0) - .5, .1
            n = np.ceil((p.max(0) + .5 - lo) / step).astype(int)
            C = np.stack(np.meshgrid(*(np.arange(k) for k in n), indexing="ij"), -1).reshape(-1, 2) * step + lo + step / 2
            wide = ndimage.distance_transform_edt(inside(C, p).reshape(n)) * step >= .58
            zones, _ = ndimage.label(wide, np.ones((3, 3)))
            W, Z = C[zones.ravel() > 0], zones.ravel()[zones.ravel() > 0]
            seen = set()
            for d in [*links[r["id"]].values(), *(q for q in plan.get("ports", []) if q["opens_to"] == r["id"])]:
                gap = np.linalg.norm(W - d["at"], axis=1) if len(W) else np.array([9])
                seen.add(int(Z[gap.argmin()]) if gap.min() < 1.1 else -1)
            if len(seen) > 1 or -1 in seen:
                wrong.append(f"{r['id']} is narrower than 1.2 m somewhere between its doors")
    listed = {(c["part"], c["room"]) for c in plan.get("hull_changes", [])}
    for i, m in hull["rooms"].items():
        if m["outside"] > (25 if V[i][0].get("kind") == "bridge" else 0 if V[i][0].get("source") != "ship" else 100):
            wrong.append(f"{i} sticks out of the hull: {m['outside']}% of its walls, for example at {m['where']}")
        for part, (m2, deep) in m["cuts"].items():
            if (part, i) not in listed:
                wrong.append(f"hull part {part} cuts {deep} m into {i} ({m2} m2) and isn't in hull_changes")
    return wrong


COLORS = dict(bridge="#4f7cac", briefing="#7fa6cc", engine="#d9822b", medical="#4fa38a", commons="#d8b24a", crew_quarters="#8f7ab8", officer_quarters="#b39ad6",
              cargo="#9b8468", airlock="#5fb3c9", security="#b5554d", science_lab="#6fae5c", transporter="#cf78a8", hallway="#e4e6ea", lift="#59626f", ladder="#8d97a5", other="#b8bcc4")


def draw(plan, hull, path):
    """Each deck beside the next, bow at the top, inside the cut hull."""
    from PIL import Image, ImageDraw, ImageFont
    font = lambda s: ImageFont.truetype("segoeui.ttf", s)                  # noqa: E731
    pts = np.array([p for l in hull["slices"].values() for s in l for p in s] + [p for r in plan["rooms"] + plan["connectors"] for p in r["outline"]])
    lo, hi = pts.min(0) - 2, pts.max(0) + 2
    decks = sorted(plan["decks"], key=lambda d: -d["floor"])
    s = min(1900 / (hi[1] - lo[1]), 4200 / ((hi[0] - lo[0]) * len(decks)))
    w, h = int((hi[0] - lo[0]) * s), int((hi[1] - lo[1]) * s)
    w = max(w, 420)
    im = Image.new("RGB", (w * len(decks) + 40, h + 170), "#ffffff")
    g = ImageDraw.Draw(im)
    g.text((24, 14), plan["ship"].replace("-", " ").title(), fill="#1c222b", font=font(40))
    floors = {d["id"]: d["floor"] for d in decks}
    for i, d in enumerate(decks):
        mid = 20 + i * w + w / 2
        at = lambda p: (mid - (p[0] - (lo[0] + hi[0]) / 2) * s, 140 + (p[1] - lo[1]) * s)     # noqa: E731,B023  port is left, seen from above
        g.text((20 + i * w + 8, 74), f"{d['name']}  (floor {d['floor']:+.1f} m)", fill="#1c222b", font=font(26))
        for a, b in hull["slices"][d["id"]]:
            g.line([at(a), at(b)], fill="#a3abb8", width=1)
        shown = [(r, p) for r, p, a, b in volumes(plan) if d["id"] in r.get("stops", [r.get("deck")]) or ("stops" in r and a < d["floor"] < b)]
        for r, p, a, b in volumes(plan):                                   # the upper part of a tall room from a lower deck, or the reverse
            if "stops" not in r and r["deck"] != d["id"] and a < d["floor"] + 1.2 < b:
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
        for r, p in shown:
            label = r["id"].replace("Room_", "").replace("_", " ")
            size = 22 if r["id"].startswith("Room_") else 13
            while size > 11 and g.textlength(label, font=font(size)) > (p[:, 0].max() - p[:, 0].min()) * s - 6:
                size -= 1
            x, y = at((p.min(0) + p.max(0)) / 2)
            g.text((x, y), label, fill="#10141a", font=font(size), anchor="mm", stroke_width=2, stroke_fill="#ffffff")
    bar = 10 * s
    g.line([(24, h + 156), (24 + bar, h + 156)], fill="#1c222b", width=4)
    g.text((34 + bar, h + 142), "10 m", fill="#1c222b", font=font(20))
    im.save(path)


if __name__ == "__main__":
    if "measure" in sys.argv:
        measure(*sys.argv[sys.argv.index("measure") + 1:][:3])
        sys.exit()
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
    plan = json.load(open(f"{ROOT}/floor-plans/{ship}.json", encoding="utf8"))
    measured = in_blender(ship, "check")
    draw(plan, measured, f"{ROOT}/floor-plans/{ship}.png")
    problems = check(plan, measured)
    print("\n".join(problems) or f"{ship}: every room fits, connects and is named to the standard")
    sys.exit(bool(problems))
