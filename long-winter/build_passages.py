"""Builds the passages of the Long Winter in plain shapes: hallways, porches, door frames, stairs and the lift, straight from the floor plan, with their collision.

    python tools/run_blender.py --shape long-winter/build_passages.py <out folder>

Writes long_winter_hallways.glb. Node names as on every ship: Hallway_nn, Door_nn, Lift_nn and Lift_nn_Stop_<deck>, Ladder_nn and Ladder_nn_Stop_<deck>.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import form  # noqa: E402
from form import *  # noqa: E402,F403
from form import bmesh, bpy, math  # noqa: E402

OUT = os.path.abspath(form.kit.ARGS[0])
root = empty("LongWinterHallways", None)
WALL, THICK = .10, .20
V = Vector
DOORS = PLAN["doors"]


def both(bm, name, parent=root, at=(0, 0, 0), turn=None):
    """A part that one sees, and the same as something to walk on or bump into."""
    ob = finish(bm, name, parent, at)
    c = bpy.data.objects.new("Collision_" + name, ob.data)
    form.kit.link(c, parent, at)
    c.hide_render = True
    return ob


def prism(bm, quad, low, high, mat):
    """An upright block over a quad of (x, y), with its floor and ceiling at each corner's height."""
    loft(bm, [[V((x, y, z)) for (x, y), z in zip(quad, low)], [V((x, y, z)) for (x, y), z in zip(quad, high)]], [mat], (mat, mat))


def edges(c):
    O = c["outline"]
    return list(zip(O, O[1:] + O[:1]))


def signed(O):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(O, O[1:] + O[:1])) / 2


def on_edge(d, a, b):
    """Where along the edge from a to b a door stands, or None if it isn't in it."""
    k = form.across(d)
    if abs(a[k] - b[k]) > 1e-6 or abs(a[k] - d["at"][k]) > .25:
        return None
    u = d["at"][1 - k]
    lo, hi = sorted((a[1 - k], b[1 - k]))
    return u if lo <= u <= hi else None


def gate(d):
    """How high the floor is in a door."""
    return d.get("floor", DECK[d["deck"]])


for c in PLAN["connectors"]:
    if c["kind"] != "hallway":
        continue
    bm, H = bmesh.new(), c["height"]
    parts = tiles(c)
    floor = parts[0][4]
    for x0, x1, y0, y1, f in parts:
        quad = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        z = [f(*q) for q in quad]
        prism(bm, quad, [h - THICK for h in z], z, METAL)
        prism(bm, quad, [h + H for h in z], [h + H + .08 for h in z], LINING)
    way = 1 if signed(c["outline"]) > 0 else -1
    ports = [q for q in PLAN["ports"] if q["opens_to"] == c["id"]]
    for a, b in edges(c):
        L = math.dist(a, b)
        t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        n = (t[1] * way, -t[0] * way)
        cuts = {0.0, L}
        if "slope" in c:                              # the wall bends where the floor does
            for s in c["slope"]:
                u = (s[0] - a[0]) * t[0] + (s[1] - a[1]) * t[1]
                if 0 < u < L:
                    cuts.add(u)
        doors = [(abs(d["at"][1 - form.across(d)] - a[1 - form.across(d)]), d.get("width", 1.2) / 2, gate(d), d["height"]) for d in DOORS if c["id"] in d["between"] and on_edge(d, a, b) is not None]
        doors += [(math.dist(a, q["at"]), .96, DECK[c["deck"]] + .1, 1.92) for q in ports if min(math.dist(a, q["at"]), math.dist(b, q["at"])) < L and abs((q["at"][0] - a[0]) * n[0] + (q["at"][1] - a[1]) * n[1]) < .1]
        for u, w, *_ in doors:
            cuts |= {max(0, u - w), min(L, u + w)}
        cuts = sorted(cuts)
        for u0, u1 in zip(cuts, cuts[1:]):
            if u1 - u0 < 1e-4:
                continue
            ends = [(a[0] + t[0] * u, a[1] + t[1] * u) for u in (u0, u1)]
            quad = [ends[0], ends[1], (ends[1][0] + n[0] * WALL, ends[1][1] + n[1] * WALL), (ends[0][0] + n[0] * WALL, ends[0][1] + n[1] * WALL)]
            z = [floor(*ends[0]), floor(*ends[1])]
            z = [z[0], z[1], z[1], z[0]]
            hole = next((q for q in doors if q[0] - q[1] < (u0 + u1) / 2 < q[0] + q[1]), None)
            if hole:
                prism(bm, quad, [hole[2] + hole[3]] * 4, [h + H for h in z], LINING)
                if hole[2] - min(z) > .02:
                    prism(bm, quad, [h - THICK for h in z], [hole[2]] * 4, LINING)
            else:
                prism(bm, quad, [h - THICK for h in z], [h + H for h in z], LINING)
    both(bm, c["id"])

BOX = {c["id"]: c["outline"] for c in PLAN["connectors"] + PLAN["rooms"]}
for d in DOORS:                                       # the frame that leads through the wall, from one side's edge to the other's
    k, (x, y), w, z = form.across(d), d["at"], d.get("width", 1.2) / 2, gate(d)
    reach = []
    for i in d["between"]:
        near = [a[k] for a, b in zip(BOX[i], BOX[i][1:] + BOX[i][:1]) if a[k] == b[k] and min(a[1 - k], b[1 - k]) - .05 <= d["at"][1 - k] <= max(a[1 - k], b[1 - k]) + .05]
        reach.append(min(near, key=lambda q: abs(q - d["at"][k])) if near else d["at"][k])
    lo, hi = min(reach), max(reach)
    e = empty(d["id"], root, (x, y, z), 0 if k else 90)
    if hi - lo > .02:
        bm = bmesh.new()

        def bar(u0, u1, z0, z1, mat):
            s, p = (u1 - u0, hi - lo), ((u0 + u1) / 2, (lo + hi) / 2)
            block(bm, (*(p if k else p[::-1]), (z0 + z1) / 2), (*(s if k else s[::-1]), z1 - z0), mat)
        u = d["at"][1 - k]
        bar(u - w - .1, u + w + .1, z - THICK, z, WOOD)
        bar(u - w - .1, u + w + .1, z + d["height"], z + d["height"] + .1, WOOD)
        for s in (-1, 1):
            a, b = sorted((u + s * w, u + s * (w + .1)))
            bar(a, b, z, z + d["height"], WOOD)
        both(bm, d["id"] + "_Frame")

for c in PLAN["connectors"]:
    if "stops" not in c:
        continue
    (x0, x1), (y0, y1) = ((min(q), max(q)) for q in zip(*c["outline"]))
    zs = [DECK[s] for s in c["stops"]]
    H = c["height"]
    own = [d for d in DOORS if c["id"] in d["between"]]
    sides = {(-1 if d["at"][0] < (x0 + x1) / 2 else 1) for d in own}              # where its doors are
    side = 1 if x0 < 0 else -1
    face = x0 if side < 0 else x1
    bm = bmesh.new()
    for y in (y0 - WALL / 2, y1 + WALL / 2):
        block(bm, ((x0 + x1) / 2, y, (min(zs) + max(zs) + H) / 2), (x1 - x0 + WALL * 2, WALL, max(zs) - min(zs) + H + .6), LINING)
    for s in (-1, 1):
        m, mine = (x0 - WALL / 2 if s < 0 else x1 + WALL / 2), sorted([d for d in own if (d["at"][0] < (x0 + x1) / 2) == (s < 0)], key=gate)
        at, top = min(zs) - .3, max(zs) + H + .3
        for d in mine:                                # the wall with the doors, from each floor to the next
            z, u, w = gate(d), d["at"][1], d.get("width", 1.2) / 2
            if z > at:
                block(bm, (m, (y0 + y1) / 2, (at + z) / 2), (WALL, y1 - y0, z - at), LINING)
            at = z + d["height"]
            for a, b in ((y0, u - w), (u + w, y1)):
                if b - a > .01:
                    block(bm, (m, (a + b) / 2, (z + at) / 2), (WALL, b - a, at - z), LINING)
        block(bm, (m, (y0 + y1) / 2, (at + top) / 2), (WALL, y1 - y0, top - at), LINING)
    block(bm, ((x0 + x1) / 2, (y0 + y1) / 2, max(zs) + H + .25), (x1 - x0, y1 - y0, .1), LINING)
    mid = V(((x0 + x1) / 2, (y0 + y1) / 2, 0))
    if c["kind"] == "lift":
        both(bm, c["id"] + "_Shaft")
        rest = DECK["Deck_02"]                                        # where the watch room is
        car = empty(c["id"], root, mid + V((0, 0, rest)))
        bm = bmesh.new()
        X, Y = (x1 - x0) / 2, (y1 - y0) / 2
        block(bm, (0, 0, -.06), (X * 2 - .02, Y * 2 - .06, .12), WOOD)
        block(bm, (0, 0, H + .04), (X * 2 - .06, Y * 2 - .06, .08), LINING)
        for p, s in (((0, -Y + .05, H / 2), (X * 2 - .06, .05, H)), ((0, Y - .05, H / 2), (X * 2 - .06, .05, H)), *([((-side * (X - .05), 0, H / 2), (.05, Y * 2 - .06, H))] if len(sides) == 1 else [])):
            block(bm, p, s, WOOD)
        both(bm, c["id"] + "_Car", car)
    else:
        for z in zs:                                  # a landing beside each door, and the stairs in the other half of the well
            lx0, lx1 = sorted((face, face - side * 1.0))
            block(bm, ((lx0 + lx1) / 2, mid.y, z - .1), (1.0, y1 - y0, .2), METAL)
            if z > min(zs) + .1:
                block(bm, (face - side * .98, mid.y, z + .5), (.04, y1 - y0, 1.0), CORAL)
        both(bm, c["id"])
    for s, z in zip(c["stops"], zs):
        empty(f"{c['id']}_Stop_{s}", root, mid + V((0, 0, z)) if c["kind"] == "lift" else V((face - side * .5, mid.y, z)))
for p in PLAN["ports"]:
    empty("Entry_" + p["id"], root, (*p["at"], DECK[p["deck"]]))
form.export(os.path.join(OUT, "long_winter_hallways.glb"), root)
