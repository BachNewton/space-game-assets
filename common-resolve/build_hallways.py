"""Everything that connects the inside of the Common Resolve: hallways, lifts, ladders, doors, bulkheads and maps, in the ship's own axes and true place.

    python tools/run_blender.py common-resolve/build_hallways.py [Hallway_02 Lift_01 ...]

writes common_resolve_hallways.glb. With names it makes only those pieces, for a quick look; HALLS_OUT says into which folder.

The layout is floor-plans/common-resolve.json. One file holds all decks: lifts and ladders join them, and every picture and material is stored once.
Each hallway, lift, ladder and door is a node of its own with its own meshes, lamps and collision, so an engine can load or hide them one by one.
"""
import json
import math
import os
import subprocess
import sys

import bmesh
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]
import interior_kit as kit  # noqa: E402
import room_lamps  # noqa: E402
import solid_room  # noqa: E402
from interior_kit import RZ, T3, Matrix, Shell, Vector, X, Y, Z, block, clip, empty, facing, finish, flat_at, loft, pivot, rounded, smooth, sweep  # noqa: E402, F401

OUT = os.environ.get("HALLS_OUT", HERE)
PLAN = json.load(open(os.path.join(HERE, "..", "floor-plans", "common-resolve.json"), encoding="utf8"))
FLOOR = {d["id"]: d["floor"] for d in PLAN["decks"]}
CON = {c["id"]: c for c in PLAN["connectors"]}
DOORS = {d["id"]: d for d in PLAN["doors"]}
ONLY = [a for a in sys.argv if a.startswith(("Hallway_", "Lift_"))]
STRIP = 130                                      # watts for a square meter of light strip
PITCH = 2.25                                     # from rib to rib; every other bay is lit
DADO = {"Deck_01": "GREY", "Deck_02": "TEAL", "Deck_03": "BLUE", "Deck_04": "UMBER", "Deck_05": "BLUE", "Deck_06": "GREY"}

maps = os.path.join(kit.tempfile.gettempdir(), "common_resolve_maps")
subprocess.run(["python", os.path.join(HERE, "..", "tools", "ship_map.py"), "common-resolve", maps], check=True)
HERE_AT = json.load(open(os.path.join(maps, "maps.json"), encoding="utf8"))["decks"]

kit.start()
root = kit.new_root("CommonResolveHallways")
lamps = room_lamps.Lamps(root)
MAPS = {}
LIT = []                                         # (object name, lamp area, parent): where light strips are
EYES = []
SHELL = {}

# ================================================================ what each hallway has. Places are (x, y) on a wall
LOOK = [4.2, (-34.9, -30.5), (7.9, 12.3)]        # the lookouts of the spine: how far out, and where they begin and end
GEAR = [2.25, (-13.3, -8.7)]
spine = []
for s in (1, -1):
    side = [(1.35, -42.7)]
    for d, (a, b) in ((LOOK[0], LOOK[1]), (GEAR[0], GEAR[1]), (LOOK[0], LOOK[2])):
        side += [(1.35, a), (d, a), (d, b), (1.35, b)]
    side.append((1.35, 13.3))
    spine += [(s * x, y) for x, y in side][::s]

mid = lambda y0, k: y0 + PITCH * (k + .5)        # noqa: E731  the middle of bay k
HALLS = {
    "Hallway_01": dict(y0=-102.6, x0=.0, maps=[(1.35, mid(-102.6, 0)), (1.35, mid(-102.6, 18))], bulkheads=[("Bulkhead_01", 0, -87), ("Bulkhead_02", 0, -54)],
                       boards=[("STATUS", -1.35, mid(-102.6, 0), .74), ("WATCH", -1.35, mid(-102.6, 2), 1.50)], prints=[("MEMORIAL", -1.35, mid(-102.6, 10), 1.90), ("DRILL", -1.35, mid(-102.6, 25), .60), ("DRILL", -1.35, -89.0, .60)],
                       benches=[(1.35, mid(-102.6, 10))], water=[(1.35, mid(-102.6, 12))], lockers=[(1.35, -89.0), (1.35, mid(-102.6, 25)), (26.6, -62.95 - .0), (-26.6, -65.05)],
                       flags=[("Briefing", 1.35, -95.45), ("Medical bay", 7.45, -65.5), ("Science lab", -18.95, -65.5), ("Spine", 1.35, -43.35)],
                       signs=[("Medical bay", 1.35, -66.75, 1.90), ("Airlock", 1.35, -66.75, 1.74), ("Science lab", -1.35, -66.75, 1.90), ("Airlock 2", -1.35, -66.75, 1.74), ("Bridge", -1.35, -61.2, 1.90),
                              ("Airlock", 26.6, -65.06, 1.62), ("Airlock 2", -26.6, -62.94, 1.62)],
                       over=[(mid(-102.6, 1), (("Medical bay", "ahead"), ("Science lab", "ahead")), (("Bridge", "ahead"), ("Lift", "ahead"))),
                             (mid(-102.6, 15), (("Science lab", "left"), ("Medical bay", "right")), (("Bridge", "ahead"), ("Lift", "ahead"))),
                             (mid(-102.6, 19), (("Engine room", "ahead"), ("Cargo", "ahead")), (("Medical bay", "left"), ("Science lab", "right")))],
                       batteries=[(-1.35, -100.6, .40), (1.35, -98.9, .40), (-1.35, -95.2, .40), (1.35, -91.4, .40)]),
    "Hallway_02": dict(outline=spine, y0=-41.6, maps=[(1.35, mid(-41.6, 0))], bulkheads=[("Bulkhead_03", 0, -21.0)], lockers=[(-1.35, mid(-41.6, 0)), (-1.35, mid(-41.6, 21))], stores=[(-2.25, -12.45, False), (-2.25, -11.84, True)],
                       prints=[("DRILL", -2.25, -10.1, .60)], boards=[("WATCH", 2.25, -11.0, 1.50), ("STATUS", 1.35, mid(-41.6, 21), .62)], benches=[(2.25, -11.0), (2.9, -34.9), (-2.9, -34.9), (2.9, 7.9), (-2.9, 7.9)],
                       over=[(mid(-41.6, 1), (("Engine room", "ahead"), ("Cargo", "ahead")), (("Bridge", "ahead"), ("Medical bay", "ahead")))], signs=[], windows=True, batteries=[(s * 4.2, y, .40) for s in (1, -1) for y in (-32.7, 10.1)]),
    "Hallway_03": dict(y0=14.9, maps=[(1.35, 40.3)], lockers=[(-1.35, mid(14.9, 0)), (17, 44.33), (-17, 46.47)], boards=[("WATCH", -4.0, 46.9, 1.30), ("STATUS", 1.35, mid(14.9, 0), .62)],
                       prints=[("DRILL", -1.35, 40.3, .60)], flags=[("Cargo", 1.35, 36.8), ("Cargo 2", -1.35, 36.8)], signs=[("Airlock", 17, 46.47, 1.62), ("Airlock 2", -17, 44.33, 1.62), ("Engine room", 2.0, 46.9, 1.70), ("Forward", -6.4, 43.9, 1.80)],
                       benches=[(4.0, 46.9)]),
    "Hallway_04": dict(y0=100, x0=.9, maps=[(0, 41.2)], lockers=[(-4, 45.4)], boards=[("STATUS", 4, 45.4, .74)], signs=[("Engine room", 2.3, 46.9, 1.70)], prints=[("DRILL", -2.4, 46.9, .60)]),
    "Hallway_05": dict(y0=-102.6, maps=[(1.35, mid(-102.6, 0))], boards=[("STATUS", -1.35, mid(-102.6, 0), .62)], benches=[(-1.35, mid(-102.6, 5))], planters=[(-1.35, mid(-102.6, 4), 1.2, 0)], lockers=[(1.35, mid(-102.6, 7))], prints=[("DRILL", 1.35, mid(-102.6, 5), .60)],
                       flags=[("Commons", 1.35, -83.3)], water=[(-1.35, mid(-102.6, 7))]),
    "Hallway_06": dict(y0=-102.6, x0=1.9, maps=[(1.35, mid(-102.6, 0)), (0, -84)], boards=[("STATUS", -1.35, mid(-102.6, 0), .62)], lockers=[(9.9, -84), (-9.9, -84)], prints=[("DRILL", 8.95, -84, .60), ("DRILL", -8.95, -84, .60)],
                       flags=[("Officer quarters", 17.4, -86.8), ("Crew quarters", -17.4, -86.8)], benches=[(-1.35, mid(-102.6, 3))], water=[(1.35, mid(-102.6, 3))], low_rail=True,
                       over=[(mid(-102.6, 5), (("Crew quarters", "left"), ("Officer quarters", "right")), (("Lift", "ahead"),))],
                       signs=[("Officer quarters", 1.35, -88.05, 1.90), ("Crew quarters", -1.35, -88.05, 1.90)]),
    "Hallway_07": dict(y0=-102.6, maps=[(1.35, mid(-102.6, 0))], boards=[("STATUS", -1.35, mid(-102.6, 0), .62)], prints=[("PLAQUE", 0, -90, 1.10), ("DRILL", -3, -105.95, .60)], benches=[(3, -107.3), (-3, -107.3), (3, -109.3), (-3, -109.3)],
                       stores=[(3, -105.90, False)], flags=[("Docking port", 1.35, -94.1), ("Transporter", 1.35, -98.9), ("Security", -1.35, -98.6)], port="Port_01", petals=(("COMMON", "RESOLVE"), ("HOME PORT", "MERIDIAN")), batteries=[(3, -108.3, 1.22), (-3, -108.3, 1.22)], greet=(0, -108.3)),
    "Hallway_08": dict(y0=100, maps=[(0, -101.6)], lockers=[(-2.3, -111.3)], stores=[(3, -107.6, False), (-3, -107.6, True)], prints=[("DRILL", 2.3, -111.3, .60)], boards=[("STATUS", 3, -109.2, .74)], signs=[("Supply port", 1.25, -111.3, 1.66)], port="Port_02"),
}
# doors of the finished rooms, which bring their own leaves: how far the frame stands into the hallway, its width and height, the door's height, the file, the door there, and how far its floor lies behind the wall
FRONTS = {"Door_01": (.115, 2.40, 2.47, 2.12, "common_resolve_bridge.glb", "Door_01", .212), "Door_13": (.168, 3.90, 2.49, 2.15, "common_resolve_medical_bay.glb", "Door_01", .175),
          "Door_26": (.155, 2.50, 2.42, 2.20, "common_resolve_engine_room.glb", "Door_02", .192), "Door_27": (.155, 3.00, 2.43, 2.30, "common_resolve_engine_room.glb", "Door_01", .192)}
SEALED = {"Door_15", "Door_16", "Door_18", "Door_19", "Door_20", "Door_21", "Door_28", "Door_29"}
GAP = {"Room_Briefing": .25, "Room_Transporter": .25, "Room_Security": .25, "Room_Cargo": .35, "Room_Cargo_02": .35}


def works(name, x, y):
    """Where the ship stops being a place to live and becomes a machine: behind the middle of the spine."""
    return name in ("Hallway_03", "Hallway_04", "Hallway_08") or name == "Hallway_02" and y > -21


def lit(name, h, x, y, ax):
    """Every other bay has light. ax: the way this stretch of wall runs."""
    if any(abs(x - p[0]) + abs(y - p[1]) < .50 for p in h.get("outline", CON[name]["outline"])):
        return False                             # a strip ends before the corner
    v, v0 = (y, h["y0"]) if ax else (x, h.get("x0", .9))
    k = (v - v0) / PITCH
    return math.floor(k) % 2 == 0 and .10 < k % 1 < .90


def hallway(name):
    h, c = HALLS[name], CON[name]
    deck, H, z = c["deck"], c["height"], FLOOR[c["deck"]]
    outline = h.get("outline", c["outline"])
    top = pivot(name, (0, 0, 0), root)
    top["deck"], top["floor_m"] = deck, z
    near = Shell(outline, z, H)
    holes, mine = [], []
    for d in DOORS.values():
        if name in d["between"] and d["deck"] == deck:
            i, t = near.near(*d["at"])
            p = near.P[i] + near.dir[i] * t
            w = d.get("width", 1.2)
            if d["id"] in FRONTS:
                holes.append(dict(at=p, w=FRONTS[d["id"]][1] - .16, z0=0, z1=FRONTS[d["id"]][2] - .10))
            else:
                holes.append(dict(at=p, w=w + .10, z0=0, z1=2.25))
            mine.append((d, p, w))
    if "port" in h:
        holes.append(dict(at=(0, -111.3), w=1.30, z0=0, z1=2.25))
    flags = list(h.get("flags", ()))
    for d, p, w in mine:                         # a sign beside every lift and ladder, seen from along the hallway
        kind = next((k for k in ("Lift", "Ladder") for q in d["between"] if q.startswith(k)), None)
        i, t = near.near(*p)
        for u in (t + w / 2 + .40, t - w / 2 - .40):
            q = near.P[i] + near.dir[i] * u
            if kind and .30 < u < near.len[i] - .30 and all((q - Vector(o["at"][:2])).length > o["w"] / 2 + .25 for o in holes) and all(abs(q.x - f[1]) + abs(q.y - f[2]) > .6 for f in flags):
                flags.append((kind, q.x, q.y))
                break
    panes = []
    if h.get("windows"):
        for s in (1, -1):
            for a, b in LOOK[1:]:
                panes += [(s * LOOK[0], (a + b) / 2 + k * 1.42) for k in (-1, 0, 1)]
        holes += [dict(at=p, w=1.08, z0=.78, z1=2.07) for p in panes]

    def look(key, x, y):
        if key in ("LIT", "PALE", "BLUE", "INLAY"):
            i, _ = near.near(x, y)
            if key == "LIT" and not lit(name, h, x, y, abs(near.dir[i].y) > .5):
                return "TINT"
            if key == "LIT" and name == "Hallway_02" and abs(x) > 1.45:
                return "COOL"                    # the lookouts have a cooler light, so that the view outside wins
            if works(name, x, y):
                return {"LIT": "COOL", "INLAY": "WORKDECK", "PALE": "PLATE", "BLUE": "GREY"}[key]
        return key
    marks = []
    xs, ys = [p[0] for p in outline], [p[1] for p in outline]
    for ax, v0, vs in ((0, h.get("x0", .9), xs), (1, h["y0"], ys)):
        for k in range(math.floor((min(vs) - v0) / PITCH), math.ceil((max(vs) - v0) / PITCH) + 1):
            if k % 2 == 0:
                marks += [(ax, v0 + PITCH * (k + .10)), (ax, v0 + PITCH * (k + .90))]
    S = Shell(outline, z, H, kit.profile(H, DADO[deck]), holes, look=look, marks=marks)
    S.build(name, top)
    S.collide(name, top)
    LIT.append((name + "_Walls", name, top, S))
    SHELL[name] = S

    b = bmesh.new()
    wall = lambda x, y, up, out=0: S.at(x, y) @ facing((0, -out, up), -Y)     # noqa: E731
    # ribs and frame numbers
    busy = [(o["at"][0], o["at"][1], o["w"] / 2 + .20) for o in holes] + [(x, y, .30) for _, x, y in h.get("bulkheads", ())]
    busy += [(p.x, p.y, 1.25) for d, p, w in mine if "Room_Counsel" in d["between"]]      # its sign stands beside it
    busy += [(x, y, w / 2 + .12) for _, x, y, w in h.get("boards", []) + h.get("prints", [])] + [(x, y, .74) for x, y in h["maps"]] + [(x, y, .40) for x, y in h.get("lockers", [])] + [(x, y, .42) for x, y, _ in h.get("stores", [])]
    busy += [(x, y, .40) for _, x, y, _ in h.get("signs", [])] + [(x, y, .10) for _, x, y in flags] + [(x, y, .32) for x, y in h.get("water", [])]
    corners = [tuple(p) for p in S.P]
    frames = []
    for ax, v0, vs in ((1, h["y0"], ys), (0, h.get("x0", .9), xs)):
        for k in range(math.floor((min(vs) - v0) / PITCH), math.ceil((max(vs) - v0) / PITCH) + 1):
            v = v0 + PITCH * k
            for x0, x1, y0, y1 in S.tiles():     # only where the hallway is a plain passage
                lo, hi, c0, c1 = (y0, y1, x0, x1) if ax else (x0, x1, y0, y1)
                if c1 - c0 > 3.2 or not lo + .12 < v < hi - .12 or hi - lo < 1.5 or (ax == 0 and hi - lo < 7.5):
                    continue
                two = [(c0, v), (c1, v)] if ax else [(v, c0), (v, c1)]
                if any((abs(q[ax] - p[ax]) < .48 if ax else abs(q[0] - p[0]) < .48) and abs(q[1 - ax] - p[1 - ax]) < .02 for p in two for q in corners):
                    continue
                if any(abs(p[1 - ax] - q[1 - ax]) < .06 and abs(p[ax] - q[ax]) < q[2] or (q[2] == .30 and q[:2] == (0, q[1]) and ax and abs(p[1] - q[1]) < .3) for p in two for q in busy):
                    continue
                if ax == 0 and -1.9 < v < 1.9:
                    continue
                S.rib(b, *two[0], (c1 - c0) / 2)
                frames.append((ax, v, two))
    for ax, v, two in frames[::2]:
        x, y = two[0] if ax else two[1]
        q = .24 if ax else 0
        place_ = (x, y + .25) if ax else (x + .25, y)
        if all(abs(place_[0] - r[0]) + abs(place_[1] - r[1]) > r[2] + .12 for r in busy):
            kit.stencil(b, wall(*place_, 2.02), f"{deck[-1]}-F{round((y + 112.5 if ax else 60 + v) / 2.25):02d}", .050)
    for k, (ax, v, two) in enumerate(frames[::2]):   # battery lamps low on the walls, now left, now right, lead the way out when the power is gone
        for x, y in (two[k % 2], two[1 - k % 2]):
            place_ = (x, y + PITCH / 2) if ax else (x + PITCH / 2, y)
            if all(abs(place_[0] - r[0]) + abs(place_[1] - r[1]) > r[2] + .25 for r in busy):
                kit.battery(b, wall(*place_, .40))
                break
    for x, y, up in h.get("batteries", ()):
        m = wall(x, y, up)
        kit.battery(b, m)
        EYES.append(tuple(m @ Vector((0, 0, .35))))      # its lens is seen from the front
    # what hangs on the walls
    for n, x, y in flags:
        kit.flag(b, wall(x, y, 2.09), n, .56)
    for y, ahead, back in h.get("over", ()):     # where the way divides: seen from afar, with arrows
        F = Matrix.Translation((0, y, z))
        _, wide, high = kit.overhead(b, F, ahead, back)
        kit.hang(b, F, wide, high, H)
    for n, x, y, up in h.get("signs", ()):
        kit.sign(b, wall(x, y, up), n, .50)
    for k, x, y, w in h.get("boards", ()):
        kit.board(b, wall(x, y, 1.60), k, w)
    for k, x, y, w in h.get("prints", ()):
        kit.print_(b, wall(x, y, 1.60), k, w, w * kit.RECTS[k][3] / kit.RECTS[k][2], "BRONZE" if k != "DRILL" else "SHADE")
    for x, y in h.get("lockers", ()):
        kit.locker(b, S.at(x, y))
    for k, (x, y, open_) in enumerate(h.get("stores", ()), 1):
        kit.stores(b, S.at(x, y), f"Collision_{name}_Locker_{k}", top, open_)
    for x, y in h.get("water", ()):
        kit.water(b, S.at(x, y))
        block(f"Collision_{name}_Water", S.at(x, y) @ T3(0, -.16, .85), (.34, .32, .30), top)
    spots = []                                   # light that points at something worth reading
    for k, x, y, w in h.get("prints", ()):
        if k != "DRILL":
            for u in ((-.45, .45) if w > 1.5 else (0,)):
                m = S.at(x, y) @ T3(u, -.72, H - .02) @ Matrix.Rotation(math.pi, 4, "X")
                kit.downlight(b, m)
                spots.append((m.translation.copy(), (S.at(x, y) @ Vector((u, 0, 1.6)))))
    for d, p, w in mine:                         # and a pool of it before every door
        q = S.at(*p) @ T3(0, -(.72 if d["id"] not in FRONTS else .95), H - .02) @ Matrix.Rotation(math.pi, 4, "X")
        kit.downlight(b, q)
        spots.append((q.translation.copy(), S.at(*p) @ Vector((0, -.50, 0))))
    if h.get("windows"):                         # a lookout is dark for the stars, but its floor and seats can be seen
        for x in (-3.15, 3.15):
            for y in (-34.05, -31.9, 8.75, 10.9):
                q = T3(x, y, z + H - .02) @ Matrix.Rotation(math.pi, 4, "X")
                kit.downlight(b, q)
                spots.append((q.translation.copy(), Vector((x, y, z))))
    # pipes along the ceiling where the ship becomes a machine
    if name in ("Hallway_02", "Hallway_03"):
        y0, y1 = (-20.7, 13.27) if name == "Hallway_02" else (13.53, 43.5)
        for x, r_ in ((-.50, .034), (-.40, .022), (.48, .030)):
            kit.sweep(b, [(x, y0, z + H - .075), (x, y1, z + H - .075)], r_, kit.SHADE if r_ > .025 else kit.BRONZE, 16)
            for y in [q for q in [y0 + .9 + 1.125 * k for k in range(40)] if q < y1 - .2]:
                ring = T3(x, y, z + H - .075) @ Matrix.Rotation(math.pi / 2, 4, "X")       # a clamp: a band round the pipe, hung from the ceiling
                kit.revolve(b, [(r_ - .002, -.014), (r_ + .004, -.014), (r_ + .006, -.012), (r_ + .006, .012), (r_ + .004, .014), (r_ - .002, .014)], kit.SHADE, ring, 24, closed=False)
                kit.rounded(b, T3(x, y, z + H - .030 - (.037 - r_) / 2), (.014, .020, .050 + (.037 - r_)), kit.SHADE, .003)
                kit.rounded(b, T3(x, y, z + H - .022), (.060, .026, .008), kit.SHADE, .003)
    if "petals" in h:
        kit.petals(b, S.at(0, -111.3), *h["petals"])
        for x in (-1.90, 1.90):
            q = T3(x, -110.25, z + H - .02) @ Matrix.Rotation(math.pi, 4, "X")
            kit.downlight(b, q)
            spots.append((q.translation.copy(), Vector((x, -111.3, z + 1.15))))
    if "greet" in h:                             # where guests are received: a ring of light over a ring in the floor
        x, y = h["greet"]
        for r0, r1 in ((1.30, 1.265), (1.20, 1.19)):
            kit.revolve(b, [(r0, -.002), (r0, .0015), (r0 - .003, .003), (r1 + .003, .003), (r1, .0015), (r1, -.002)], kit.BRONZE, T3(x, y, z), 96, closed=False)
        q = T3(x, y, z + H - .02)
        kit.revolve(b, [(1.32, .004), (1.32, -.030), (1.30, -.050), (1.20, -.085), (1.185, -.085), (1.175, -.078), (1.175, -.030), (1.065, -.030), (1.065, -.078), (1.055, -.085), (1.04, -.085), (.94, -.050), (.92, -.030), (.92, .004)],
                    [kit.SHADE] * 3 + [kit.BRONZE] * 2 + [kit.SHADE, kit.LIT, kit.SHADE] + [kit.BRONZE] * 2 + [kit.SHADE] * 3, q, 96, closed=False)
    for x, y in panes:
        kit.window(b, S.at(x, y))
        block(f"Collision_{name}_Window_{kit.count('pane')[-2:]}", S.at(x, y) @ T3(0, .10, 1.42), (1.14, .10, 1.35), top)
    finish(b, name + "_Fittings", top)
    b = bmesh.new()
    skip = [(x, y, 1.6 if w > 1.2 else 1.1) for x, y, w, _ in h.get("planters", ())] + [(x, y, .50) for x, y in h.get("water", ())] + [(x, y, .60) for x, y, _ in h.get("stores", ())] + ([(0, -111.3, 5.9)] if "petals" in h else [])
    skip += [(s * 1.35, y, .62) for _, _, y in h.get("bulkheads", ()) for s in (1, -1)]
    S.handrail(b, skip)
    if h.get("low_rail"):                        # children live on this deck, and their hands need a hold too
        S.handrail(b, skip + [(x, y, 1.6) for x, y in h["benches"]], z=.62, r=.015)
    finish(b, name + "_Rails", top)
    for x, y in h.get("benches", ()):
        kit.bench(S.at(x, y), 1.50, top)
    for x, y, w, k in h.get("planters", ()):
        kit.planter(S.at(x, y), w, top, k)
    if deck not in MAPS:
        MAPS[deck] = kit.screen("map " + deck.lower(), os.path.join(maps, f"map_{deck}.png"))
    for x, y in h["maps"]:
        kit.wall_map(kit.count("Map"), S.at(x, y), MAPS[deck], HERE_AT[deck]["here"], (x, y), top)
    for n, x, y in h.get("bulkheads", ()):
        kit.bulkhead(n, T3(x, y, z), H, parent=top)

    # doors: the hallway makes each one, except that a door between two hallways belongs to the first
    for d, p, w in mine:
        n, other = d["id"], [q for q in d["between"] if q != name][0]
        F = S.at(*p)
        if n in FRONTS:
            proud, wide, high, hd, file, its, reach = FRONTS[n]
            t = kit.front(n, F, w, hd, proud, wide, high, root, reach=reach)
            t["room"], t["door_in_room"] = file, its
            if n == "Door_01":
                b = bmesh.new()
                kit.sign(b, facing((0, -proud, 2.33), -Y), "Bridge", .78)
                finish(b, n + "_Sign", t)
            continue
        if d["between"][1] == name:
            continue
        gap = GAP.get(other, .20)
        kit.door(n, F @ T3(0, gap / 2, 0), w, 2.2, gap, "pressure" if n in SEALED else "private" if other == "Room_Counsel" else "home" if "Quarters" in other else "street", n in SEALED, root, both=not other.startswith("Lift"))
        if other == "Room_Counsel":
            b = bmesh.new()
            kit.in_use(b, n + "_State", F @ T3(-w / 2 - .40, 0, 0) @ facing((0, 0, 1.55), -Y), top)
            finish(b, n + "_Sign", top)
    if "port" in h:
        port(h["port"], S.at(0, -111.3))
    if "greet" in h:
        q = [p for p in room_lamps.glowing(name + "_Fittings", "Cabin light") if p.area > .5][0]
        lamps.add(name, room_lamps.round_(q, 3, h["greet"]), 100, alert="dim", parent=top, toward=-Z, cone=110)
    for p, aim in spots:
        q = room_lamps.Patch(*(kit.np.array(v) for v in ([p], [(aim - p).normalized()], [.011])), f"{name}_Fittings/Cabin light")
        lamps.add(name, q, 24, shape="disc", toward=(aim - p).normalized(), parent=top, sizes=(.12, .12), cone=70)
    for x0, x1, y0, y1 in S.tiles():
        for i in range(max(1, round((x1 - x0) / 2.0))):
            for j in range(max(1, round((y1 - y0) / 2.0))):
                EYES.append((x0 + (x1 - x0) * (i + .5) / max(1, round((x1 - x0) / 2.0)), y0 + (y1 - y0) * (j + .5) / max(1, round((y1 - y0) / 2.0)), z + 1.5))
    return S


def port(name, F):
    """Inside a docking port: a pressure door, then three steps up through a throat to the gangway of the ship, which leads to the collar."""
    gap = .25
    top = kit.door("Door_" + name, F @ T3(0, gap / 2, 0), 1.2, 2.2, gap, "pressure", True, root)
    top["port"] = name
    b = bmesh.new()
    a0 = math.asin(.71 / .80)                    # the circle is cut by the last step
    n = 64
    ring = [(-.80 * math.cos(a), 1.2 + .80 * math.sin(a)) for a in kit.np.linspace(-a0, math.pi + a0, n)]
    door_ = kit.np.array(kit.arch(1.2, 2.2, .17, .0))
    far = kit.np.r_[0, kit.np.cumsum(kit.np.hypot(*kit.np.diff(door_, axis=0).T))]
    start = [(kit.np.interp(q, far, door_[:, 0]), kit.np.interp(q, far, door_[:, 1])) for q in kit.np.linspace(0, far[-1], n)]
    y0, y1, y2 = gap / 2 + .03, .905, .940       # from the door: the floor ends where the gangway of the ship begins, the lining reaches into its bellows
    rise = .49 / 3                               # the last step lies level with the gangway's floor
    rows = []
    for k in range(13):
        f = k / 12
        e = f * f * (3 - 2 * f)
        rows.append(([(p[0] + (q[0] - p[0]) * e, p[1] + (q[1] - p[1]) * e) for p, q in zip(start, ring)], y0 + (y2 - y0) * f))
    loft(b, [[Vector((x, y, z)) for x, z in r] for r, y in rows], lambda i, k: kit.LIT if i == 9 else kit.SHADE, closed=False, cap=False)
    step = (y1 - y0) / 3
    for k in range(3):
        kit.box(b, (0, y0 + step * (k + .5) + .01, rise * (k + 1) - .10), (1.5 - .2 * k, step + .02, .20), kit.DECK, .006)
        kit.box(b, (0, y0 + step * k + .022, rise * (k + 1) - .007), (1.20 - .16 * k, .030, .018), kit.BRONZE, .003)
        block(f"Collision_{name}_Step_{k + 1}", T3(0, y0 + step * (k + .5) + .01, rise * (k + 1) - .10), (1.4, step + .02, .20), top)
    for s in (1, -1):
        for z in (1.0,):
            kit.duty_kit.grab(b, [Vector(p) for p in ((s * .600, y0 + .08, z), (s * .535, y0 + .11, z + .01), (s * .545, y0 + .40, z + .12), (s * .60, y1 - .12, z + .2), (s * .77, y1 - .08, z + .2))], .017)
        block(f"Collision_{name}_Side_{'P' if s > 0 else 'S'}", T3(s * .80, (y0 + y2) / 2, 1.1), (.20, y2 - y0, 2.2), top)
    block(f"Collision_{name}_Roof", T3(0, (y0 + y2) / 2, 2.25), (1.6, y2 - y0, .10), top)
    finish(b, "Throat_" + name[-2:], top, recalc=False)
    at, down = F @ Vector((0, .62, 1.90)), -Z    # one lamp under the top of the lit ring, clear of the door
    q = room_lamps.Patch(*(kit.np.array(v) for v in ([at], [down], [.05])), f"Throat_{name[-2:]}/Cabin light")
    lamps.add(HALL_OF[name], q, 40, shape="disc", toward=down, parent=top, sizes=(.20, .20), cone=150, alert="dim")
    EYES.append(tuple(F @ Vector((0, .6, 1.5))))


HALL_OF = {h["port"]: n for n, h in HALLS.items() if "port" in h}
for n in HALLS:
    if not ONLY or n in ONLY:
        hallway(n)
        print("MADE", n, flush=True)
hue = {d: DADO[d] for d in FLOOR}
for k, (rest, x) in enumerate((("Deck_03", 1.35), ("Deck_03", 1.35)), 1):
    if ONLY and f"Lift_0{k}" not in ONLY:
        continue
    c = CON[f"Lift_0{k}"]
    stops = {d: FLOOR[d] for d in c["stops"]}
    car, _ = kit.lift(c["id"], c["outline"], stops, rest, 2.6, root, x)
    LIT.append((c["id"] + "_Car_Walls", c["id"], car, None))
    EYES.append(tuple(car.location + Vector((0, 0, 1.5))))
    up = [room_lamps.Patch(*(kit.np.array(v) for v in ([car.location + Z * 2.57 + Y * y], [-Z], [.5])), f"{c['id']}_Car_{part}/Ceiling panels") for y, part in ((-.3, "Ceiling"), (.3, "Walls"))]
    lamps.add(c["id"], up, 7, color=(.92, .96, 1), shape="panel", alert="dim", parent=car, toward=-Z, sizes=(.5, 1), lift=.03)
    (x0, y0), (x1, y1) = c["outline"][0], c["outline"][2]
    EYES.extend(((x0 + x1) / 2, (y0 + y1) / 2, v + .4) for v in (min(stops.values()) - .2, max(stops.values()) + 2.2, *[q + 2.55 for q in stops.values()]))
    c = CON[f"Ladder_0{k}"]
    well = kit.ladder(c["id"], c["outline"], stops, 2.4, root, -x, hue)
    b = bmesh.new()                              # which deck is this?
    for d, v in stops.items():
        n = next(q["name"] for q in PLAN["decks"] if q["id"] == d)
        for y in (c["outline"][0][1], c["outline"][2][1]):
            f = well.at(-1.95, y, v - well.floor)
            kit.sign(b, f @ facing((0, 0, 1.72), -Y), n, .50)
            if y == c["outline"][0][1]:
                kit.battery(b, f @ facing((0, 0, 1.28), -Y), .34)
    finish(b, c["id"] + "_Signs", root)
    LIT.append((c["id"] + "_Lights", c["id"], root, None))
    EYES.extend((-2.0, c["outline"][0][1] + 1.25, v) for q in stops.values() for v in (q + 1.5, q + 2.2, q + 3.4))
    print("MADE", c["id"], flush=True)

print("TRIANGLES", kit.triangles(root), flush=True)


def outer_faces():
    """The inner face of each airlock's outer door, AirlockDoorFace_nn. The door itself belongs to the ship, so its place and its movement are read from there: one clip name opens both."""
    import struct
    with open(os.path.join(HERE, "common_resolve.glb"), "rb") as f:
        n = struct.unpack("<I", f.read(20)[12:16])[0]
        j = json.loads(f.read(n))
        f.read(8)
        data = f.read()

    def values(i, k):
        a = j["accessors"][i]
        at = j["bufferViews"][a["bufferView"]].get("byteOffset", 0) + a.get("byteOffset", 0)
        v = struct.unpack_from(f"<{k * a['count']}f", data, at)
        return [v[q:q + k] for q in range(0, len(v), k)]
    named = {q["name"]: i for i, q in enumerate(j["nodes"])}
    z_up = lambda p: Vector((p[0], -p[2], p[1]))     # noqa: E731

    def shape(b):                                # X along the door, Y up, Z into the airlock; its back lies on the door
        rounded(b, T3(0, 0, .0125), (1.48, 2.14, .023), kit.SHADE, .008, 2)
        for v in (1, -1):
            kit.plate(b, flat_at(T3(-.66, .03 if v > 0 else -.99, .0235)), 1.32, .96, kit.PALE, .006, .05, pull=False)
        for s in (1, -1):                        # the bolts that hold it, and a rail for a glove
            for y in (-.84, -.28, .28, .84):
                rounded(b, T3(s * .705, y, .0285), (.050, .17, .010), kit.BRONZE, .004, 1)
        rounded(b, T3(0, 0, .0290), (1.30, .034, .009), kit.RED, .003, 1)
        for k in range(3):                       # which way it goes
            for s in (1, -1):
                loft(b, [[Vector((-.15 + .15 * k + x, .48 + s * y, z)) for x, y in (((0, 0), (.06, 0), (-.04, .13), (-.10, .13))[::s])] for z in (.0300, .0330)], kit.BLUE)
        sweep(b, smooth([Vector(p) for p in ((-.30, -.45, .029), (-.29, -.45, .0355), (.29, -.45, .0355), (.30, -.45, .029))], 3), .0035, kit.BRONZE, 8)
    mesh = kit.again("AirlockDoorFace", shape)
    for k in (1, 2, 3, 4):
        door, way = j["nodes"][named[f"AirlockDoor_{k:02d}"]], j["nodes"][named[f"Airlock_{k:02d}"]]["rotation"]
        a = 2 * math.atan2(way[1], way[3])
        out = z_up((math.sin(a), 0, math.cos(a)))
        rot = Matrix((Z.cross(-out), Z, -out)).transposed()
        place = lambda p, out=out: tuple(z_up(p) - out * .2608)     # noqa: E731
        top = pivot(f"AirlockDoorFace_{k:02d}", place(door["translation"]), rot=rot.to_euler())
        kit.place(f"AirlockDoorFace_{k:02d}_Panel", mesh, Matrix(), top)
        anim = next(q for q in j["animations"] if q["name"] == f"Airlock_{k:02d}_Open")
        ch = next(c for c in anim["channels"] if c["target"]["node"] == named[f"AirlockDoor_{k:02d}"])
        s = anim["samplers"][ch["sampler"]]
        fps = bpy.context.scene.render.fps
        clip(f"Airlock_{k:02d}_Open", top, "location", [(round(t_[0] * fps), place(p)) for t_, p in zip(values(s["input"], 1), values(s["output"], 3))], True)


outer_faces()
kit.tidy(root)
solid_room.close(root, rays=900, also=EYES, skip=[o.name for o in root.children_recursive if o.name.endswith(("_Ladder", "_State")) or "_Here" in o.name])
for name in SHELL:                              # a ceiling's back would lie level with the back of its walls
    ob = bpy.data.objects[name + "_Ceiling"]
    up = (ob.matrix_world.inverted().to_3x3() @ Vector((0, 0, .004)))
    for v in ob.data.vertices:
        if (ob.matrix_world @ v.co).z > SHELL[name].floor + SHELL[name].H + .05:
            v.co += up


def outward(name, c):
    """Into the room from the wall that a battery lamp at c hangs on, or None if it hangs on no wall (in a locker, for example)."""
    if name in SHELL:
        S = SHELL[name]
        i, t = S.near(c[0], c[1])
        return S.inw[i] if (Vector(c[:2]) - S.P[i] - S.dir[i] * t).length < .08 else None
    return Vector((0, -1 if c[1] > bpy.data.objects[name].matrix_world.translation.y else 1))       # on the side walls of a lift


BATTERIES = {**{n: n + "_Fittings" for n in SHELL}, **{n: n + "_Car_Panel" for n in ("Lift_01", "Lift_02") if n + "_Car_Panel" in bpy.data.objects}}
bpy.context.view_layer.update()
for name, holder in BATTERIES.items():           # the lens lies so close to its wall that looks from behind count: turn it to the room
    ob = bpy.data.objects[holder]
    k = next((i for i, m in enumerate(ob.data.materials) if m.name == "Emergency light"), None)
    if k is None:
        continue
    sheet = solid_room.Sheet(ob.data)
    N, C = sheet.geometry()
    back = kit.np.zeros(len(N), bool)
    for f in kit.np.flatnonzero(sheet.mat == k):
        d = outward(name, ob.matrix_world @ Vector(C[f]))
        back[f] = d is not None and (ob.matrix_world.to_3x3() @ Vector(N[f])).to_2d().normalized().dot(d) < -.5
    sheet.flip(back)
    sheet.write()
for name in ("Lift_01", "Lift_02"):              # the same for the ceiling of a lift's car, one flat sheet that closes off its shaft
    ob = bpy.data.objects.get(name + "_Car_Ceiling")
    if ob:
        sheet = solid_room.Sheet(ob.data)
        sheet.flip((sheet.geometry()[0] @ kit.np.array(ob.matrix_world.to_3x3()).T)[:, 2] > 0)
        sheet.write()
for ob, area, parent, shell in LIT:
    w = {"Lift": 50, "Ladd": 110}.get(area[:4], STRIP)
    if shell:
        kit.ceiling(lamps, ob, area, shell, parent=parent)
    kit.strips(lamps, ob, area, "Cabin light", w, parent=parent, shell=shell, alert="dim", power_loss="dim" if area.startswith("Ladder") else "off")
    kit.strips(lamps, ob, area, "Work light", w, parent=parent, shell=shell, color=(.80, .90, 1), alert="dim")
    kit.strips(lamps, ob, area, "Signal light", 24, 16, parent=parent, shell=shell, color=(.45, .65, 1), alert="red")
for name in (*HALLS, "Ladder_01", "Ladder_02", "Lift_01", "Lift_02"):
    ob = bpy.data.objects.get(name + ("_Fittings" if name in HALLS else "_Signs" if name.startswith("Ladder") else "_Car_Panel"))
    if ob and any(m.name == "Emergency light" for m in ob.data.materials):
        for p in room_lamps.glowing(ob.name, "Emergency light"):
            if p.area > .004:
                d = outward(name, p.middle) if name in BATTERIES else None
                if d is not None and Vector(p.normal[:2]).dot(d) < -.5:
                    print("WRONG a battery lamp shines into the wall", name, [round(float(v), 2) for v in p.middle])
                lamps.add(name, p, 30 if name[:4] != "Lift" else 14, color=(.70, .84, 1), normal="off", alert="off", power_loss="on", parent=ob.parent)
for ob in root.children_recursive:               # a game draws on the glass of the maps: TEXCOORD_1 runs 0 to 1 over the pane, as on every other glass
    if ob.type == "MESH" and ob.name.startswith("Map_") and ob.name.endswith("_Screen") and len(ob.data.uv_layers) == 1:
        uv = kit.np.empty(len(ob.data.loops) * 2)
        ob.data.uv_layers[0].data.foreach_get("uv", uv)
        ob.data.uv_layers.new(name="Glass").data.foreach_set("uv", uv)
kit.seats()
lamps.report()
kit.export(root, os.path.join(OUT, "common_resolve_hallways.glb"))
