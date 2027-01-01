"""Says which lamps of a room an engine keeps when it can't burn them all, in the extras of each lamp of a finished .glb.

    python tools/lamp_priority.py <room.glb> [...]

    priority   1: keep it. Nowhere are more than 16 of these within 12 m of a person in the same room, hallway, lift
               or ladder, on the same deck, in any of the three light settings
               2: next. Fills in between
               3: first to go. A faint line, whose own glow already shows where it is
    alone_cd   only on lamps of priority 1: the candela to use instead of the file's when only these burn. They then take over the light of the others,
               so the room keeps most of its brightness. In an alert or a power loss the lamp's word applies to it as to the file's own value

Lamps that wait for a power loss come first: nothing else burns then. Nothing but the extras changes. interior_kit.export() calls this for every room it writes.
"""
import json
import math
import re
import struct
import sys

NEAR, MOST, DECK = 12, 16, 2.4                   # meters, lamps, and how far above or below still counts as the same deck
BOOST = 3                                        # a lamp takes over light until it is this many times as bright: more would show as a bright spot
SHARE = dict(same=1, dim=1, red=1, on=1, flash=1, off=0)
RED = .12                                        # the lines that turn red carry an alert, so they count for at least this share of the light
FAINT = 1200                                     # candela: a strip below this is a line of light and not what lights the room


def read(path):
    d = open(path, "rb").read()
    n = struct.unpack("<I", d[12:16])[0]
    return json.loads(d[20:20 + n]), d[20 + n:]


def write(path, j, rest):
    t = json.dumps(j, separators=(",", ":"), ensure_ascii=False).encode()
    t += b" " * (-len(t) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sIIII", b"glTF", 2, 20 + len(t) + len(rest), len(t), 0x4E4F534A) + t + rest)


def places(j):
    """Node index: its place, in the file's axes (y up)."""
    def turn(q, v):
        x, y, z, w = q
        tx, ty, tz = 2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0])
        return [v[0] + w * tx + y * tz - z * ty, v[1] + w * ty + z * tx - x * tz, v[2] + w * tz + x * ty - y * tx]

    out = {}

    def go(i, chain):
        n = j["nodes"][i]
        chain = chain + [n]
        p = [0, 0, 0]
        for m in reversed(chain):
            if "matrix" in m:
                a = m["matrix"]
                p = [sum(a[4 * c + r] * (p + [1])[c] for c in range(4)) for r in range(3)]
            else:
                p = turn(m.get("rotation", (0, 0, 0, 1)), [a * b for a, b in zip(p, m.get("scale", (1, 1, 1)))])
                p = [a + b for a, b in zip(p, m.get("translation", (0, 0, 0)))]
        out[i] = p
        for c in n.get("children", ()):
            go(c, chain)
    for r in j["scenes"][j.get("scene", 0)]["nodes"]:
        go(r, [])
    return out


def rank(path):
    j, rest = read(path)
    at, lights, L = places(j), j.get("extensions", {}).get("KHR_lights_punctual", {}).get("lights", []), []
    for i, n in enumerate(j["nodes"]):
        if not n.get("name", "").startswith("Lamp_") or "shape" not in n.get("extras", {}):
            continue
        k = next((q["extensions"]["KHR_lights_punctual"]["light"] for q in (n, *(j["nodes"][c] for c in n.get("children", ()))) if "KHR_lights_punctual" in q.get("extensions", {})), None)
        e = n["extras"]
        L.append(dict(e=e, p=at[i], cd=lights[k]["intensity"] if "full_cd" not in e else e["full_cd"], waits="full_cd" in e, name=n["name"]))
    for l in L:                                  # a hallway, a lift and a ladder each count by themselves: a door or a deck lies between them
        m = re.match(r"Lamp_((Hallway|Lift|Ladder)_\d+)", l["name"])
        l["place"] = m[1] if m else ""
    near = lambda a, b: a["place"] == b["place"] and abs(a["p"][1] - b["p"][1]) < DECK and math.hypot(a["p"][0] - b["p"][0], a["p"][2] - b["p"][2]) < NEAR      # noqa: E731
    burns = [lambda l: not l["waits"], lambda l: SHARE[l["e"]["alert"]] and (not l["waits"] or l["e"]["alert"] in ("on", "flash")),
             lambda l: SHARE[l["e"]["power_loss"]] and (not l["waits"] or l["e"]["power_loss"] in ("on", "flash"))]
    close = [[b for b, m in enumerate(L) if near(l, m)] for l in L]
    kind = [(l["name"][5:].rsplit("_", 1)[0], l["e"]["surface"].split("/")[-1], l["e"]["alert"], l["e"]["power_loss"]) for l in L]
    for l in L:
        l["e"].pop("alone_cd", None)
        l["e"]["priority"] = 2 if l["waits"] or l["cd"] >= FAINT or l["e"]["shape"] != "strip" else 3
    gives = [[l["cd"] / (sum((p - q) ** 2 for p, q in zip(l["p"], m["p"])) + 4) for m in L] for l in L]      # what lamp i gives at the place of lamp k
    peers = [[k for k in range(len(L)) if kind[k] == kind[i]] for i in range(len(L))]
    whole = [sum(gives[k][i] for k in range(len(L)) if not L[k]["waits"] and k in close[i]) or 1 for i in range(len(L))]
    own = [sum(gives[k][i] for k in peers[i]) for i in range(len(L))]
    kept, count, left = [], [[0] * len(L) for _ in burns], set(range(len(L)))

    def need(i):                                 # how much of the light at this place comes from its kind, and how little of that the kept ones give so far
        part = 9 if L[i]["waits"] else max(own[i] / whole[i], RED if L[i]["e"]["alert"] == "red" else 0)
        return part / (sum(gives[k][i] for k in peers[i] if k in chosen) / own[i] + .05)
    chosen = set()
    while left:                                  # so every kind is thinned out evenly, and the room keeps its balance of light
        i = max(sorted(left), key=need)
        left.discard(i)
        states = [s for s, b in enumerate(burns) if b(L[i])]
        if any(count[s][k] >= MOST for s in states for k in close[i]):
            continue
        for s in states:
            for k in close[i]:
                count[s][k] += 1
        kept.append(i)
        chosen.add(i)
        L[i]["e"]["priority"] = 1
    extra = {i: 0.0 for i in kept}
    for i, l in enumerate(L):                    # the others' light goes to the kept ones of their kind, mostly to the nearest
        if l["e"]["priority"] == 1 or l["waits"]:
            continue
        to = [k for k in peers[i] if k in chosen] or [k for k in kept if not L[k]["waits"] and k in close[i]]
        w = {k: gives[i][k] ** 2 / L[k]["cd"] ** .5 for k in to}
        for k in to:
            extra[k] += l["cd"] * w[k] / sum(w.values())
    for i in kept:
        if not L[i]["waits"]:
            L[i]["e"]["alone_cd"] = round(min(L[i]["cd"] + extra[i], L[i]["cd"] * BOOST))
    write(path, j, rest)
    n = [sum(l["e"]["priority"] == k for l in L) for k in (1, 2, 3)]
    most = [max(c, default=0) for c in count]
    lit = sum(l["cd"] for l in L if not l["waits"]) or 1
    own, alone = (sum(f(L[i]) for i in kept if not L[i]["waits"]) / lit for f in (lambda l: l["cd"], lambda l: l["e"]["alone_cd"]))
    print(f"PRIORITY {path}: {n[0]} lamps to keep, {n[1]} next, {n[2]} first to go. At most {most[0]} kept ones near a person, {most[1]} in an alert, {most[2]} in a power loss. "
          f"They hold {own:.0%} of the light, and {alone:.0%} with alone_cd")


if __name__ == "__main__":
    for a in sys.argv[1:]:
        rank(a)
