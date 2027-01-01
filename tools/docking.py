"""Tests whether ships can dock at stations and at each other, by the rules of docking-standard.md.

    python tools/docking.py                                         every station and every ship against the docking space (ENVELOPE)
    python tools/docking.py --station new.glb --full ship.glb       one station; several names or .glb files may follow, and the same for --ship. --full: the ship in its other berths
    python tools/docking.py --pairs                                 hull against hull: every ship at every station, or the ones named
    python tools/docking.py --meet --ship new.glb                   hull against hull: that ship with every other ship and with its twin

More than 4 models are compared on GitHub's runners (farm.py): --farm does that for any, --here for none.
The docking space is one round shape around the line through a port. A station leaves it free in front of a collar in each berth, also while its own ship lies in the
others. A ship fits into it behind one of its collars, reached out 6 m. So whatever passes alone also fits with everything else that passes.
KNOWN names the old models that don't pass, and why. Any other failure stops the test, and so does a name on that list that passes: take it off.

Hull against hull, two collars are put face to face and the ship is turned round their axis in 24 steps, while both hulls are compared in cells of 0.75 m.
A pair passes if some angle leaves them clear with the ship's port reaching out 6 m at most. A berth's collar is taken to
reach as far as its home ship's collars at Dock_nn_Rest, or as far as its Gangway_Extend clip brings it. Everything else on the station stands
as it does in the file. The hulls are sampled with points, so a part under about half a meter across may be missed.
"""
import json
import os
import re
import struct
import sys
import tempfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_set import values  # noqa: E402
from ports import matrix  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = dict(zip("""borrowed-fortune common-resolve compound-interest foregone-conclusion lamp-unbroken long-winter oathkeepers-anvil open-horizon second-memory
                standing-order still-reckoning unanimous unspoken-answer""".split(),
                """finders_wharf open_door fair_exchange ample_provision returning_place near_shelter common_hearth common_harbor open_stacks
                central_registry long_proof the_threshold quiet_address""".split()))
SKIP = ("collision", "trigger", "beam_", "fx_", "hologram", "grab", "bayfield", "barrier")      # a ship's or station's own shield wall is solid
CELL, GAPS, REACH, TURNS = .75, (0, 3, 6, 10, 20, 40, 80), 6, 24
ENVELOPE = ((0, 20), (5, 75), (10, 90), (400, 90))                     # meters behind the two faces that meet, and the radius that is free or filled there
OLD = "built before the docking space, waits to be built anew"
KNOWN = {**dict.fromkeys("""finders_wharf open_door fair_exchange ample_provision returning_place near_shelter common_hearth common_harbor open_stacks central_registry
                         long_proof the_threshold quiet_address""".split(), OLD),
         "foregone_conclusion": "its collars lie 7 m deep between parts of the hull", "standing_order": "its free collars sit at one end of a 190 m hull",
         "unanimous": "2 km long, and its collars lie deep between its parts"}
ESCAPE = 2.2                                                           # the collars themselves, and the tunnel between them, may touch


def load(path):
    """World matrices at rest, and at the end of every gangway clip; and all triangles that are solid, at rest. glTF axes."""
    with open(path, "rb") as f:
        blob = f.read()
    n = struct.unpack("<I", blob[12:16])[0]
    j, data = json.loads(blob[20:20 + n]), blob[28 + n:]
    nodes, moved = [dict(x) for x in j["nodes"]], {}
    for a in j.get("animations", []):
        if re.fullmatch(r"Berth_\d\d_Gangway_Extend", a["name"]):
            for c in a["channels"]:
                moved.setdefault(c["target"]["node"], {})[c["target"]["path"]] = values(j, data, a["samplers"][c["sampler"]]["output"]).astype(float)[-1].tolist()
    rest, out, T = {}, {}, []
    todo = [(r, np.eye(4), np.eye(4)) for r in j["scenes"][j.get("scene", 0)]["nodes"]]
    while todo:
        i, M, E = todo.pop()
        x, name = nodes[i], nodes[i].get("name", str(i))
        M, E = M @ matrix(x), E @ matrix({**x, **moved.get(i, {})})
        rest[name], out[name] = M, E
        if "mesh" in x and "skin" not in x and not any(k in name.lower() for k in SKIP):
            for p in j["meshes"][x["mesh"]]["primitives"]:
                v = values(j, data, p["attributes"]["POSITION"]).astype(float) @ M[:3, :3].T + M[:3, 3]
                T.append(v[values(j, data, p["indices"]).ravel().astype(int).reshape(-1, 3)] if "indices" in p else v.reshape(-1, 3, 3))
        todo += [(c, M, E) for c in x.get("children", [])]
    return rest, out, np.concatenate(T)


def cloud(T, dense):
    rng = np.random.default_rng(0)
    area = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2
    k = np.repeat(np.arange(len(T)), rng.poisson(area * dense))
    u, v = rng.random((2, len(k)))
    q = u + v > 1
    u[q], v[q] = 1 - u[q], 1 - v[q]
    t = T[k]
    return t[:, 0] + u[:, None] * (t[:, 1] - t[:, 0]) + v[:, None] * (t[:, 2] - t[:, 0])


def ports(W):
    """Name, place and outward direction of every small collar. A marker's -Y in Blender is +Z in the file."""
    return [(k, W[k][:3, 3], W[k][:3, 2] / np.linalg.norm(W[k][:3, 2])) for k in sorted(W) if re.fullmatch(r"Port_\d\d", k)]


def model(path):
    rest, out, T = load(path)
    return rest, out, cloud(T, 3 if np.ptp(T.reshape(-1, 3), axis=0).max() < 600 else .8)


def frame(d):
    a = np.array([0, 1, 0.]) if abs(d[1]) < .9 else np.array([0, 0, 1.])
    x = np.cross(a, d)
    x /= np.linalg.norm(x)
    return np.stack([x, np.cross(d, x), d], 1)


def mate(A, pa, da, B, pb, db, gaps):
    """The smallest gap between two collars at which some angle leaves the hulls clear of each other, and that angle."""
    far = lambda P, p: min(np.linalg.norm(P - p, axis=1).max() + 85, 800)   # noqa: E731
    X, Y = (A - pa) @ frame(da), (B - pb) @ frame(-db)
    ra, rb = far(A, pa), far(B, pb)
    X, Y = X[np.linalg.norm(X, axis=1) < rb], Y[np.linalg.norm(Y, axis=1) < ra]
    X, Y = (P[~((np.hypot(P[:, 0], P[:, 1]) < ESCAPE) & (abs(P[:, 2]) < 3))] for P in (X, Y))
    lo = X.min(0) - 1
    n = np.ceil((X.max(0) + 1 - lo) / CELL).astype(int)
    full = np.zeros(n, bool)
    full[tuple(((X - lo) / CELL).astype(int).T)] = True
    Y = np.random.default_rng(0).permutation(Y[Y[:, 2] < X[:, 2].max() + 1])

    def hits(P, k, g):
        c, s = np.cos(2 * np.pi * k / TURNS), np.sin(2 * np.pi * k / TURNS)
        I = ((np.stack([c * P[:, 0] - s * P[:, 1], s * P[:, 0] + c * P[:, 1], P[:, 2] + g], 1) - lo) / CELL)
        I = I[((I > 0) & (I < n)).all(1)].astype(int)
        return full[tuple(I.T)].sum()
    for g in gaps:
        for k in range(TURNS):
            if hits(Y[:max(4000, len(Y) // 40)], k, g) <= 3 and hits(Y, k, g) <= 3:
                return g, k * 360 // TURNS
    return None


def berths(rest, out, home):
    """Where ships connect: (the station's marker, place, direction), and the home ship's own place in each berth."""
    lie = {k[5:7]: rest[k] for k in sorted(rest) if re.fullmatch(r"Dock_\d\d_Rest", k)}
    found = []
    for n, M in lie.items():
        for k, p, d in ports(home):
            at, way = M[:3, :3] @ p + M[:3, 3], -(M[:3, :3] @ d)
            near = [q for q, c, e in ports(rest) if abs((c - at) @ way) < 60 and np.linalg.norm(np.cross(c - at, way)) < 3 and e @ way > .9]
            found += [(near[0], at, way)] if near else []
    return found + [(k, p, d) for k, p, d in ports(out) if k not in [f[0] for f in found]], lie


def strays(x, r):
    """How many points lie in the docking space, and where the worst is: x meters in front of the face, r from the axis."""
    d, q = np.array(ENVELOPE, float).T
    deep = np.interp(x, d, q) - r
    bad = (x > .3) & (x < d[-1]) & (deep > 0) & ~((r < ESCAPE) & (x < 3))
    k = np.argmax(np.where(bad, deep, -1)) if bad.any() else None
    return int(bad.sum()), None if k is None else f"{x[k]:.0f} m out it leaves {r[k]:.0f} m of {np.interp(x[k], d, q):.0f}"


def space(job):
    """One station or ship against the docking space: what fails, or nothing."""
    path, ship, home, kept = job
    with np.load(kept[path], allow_pickle=True) as S:
        P, (rest, out) = S["P"], S["W"]
    if ship:
        d, q = np.array(ENVELOPE, float).T
        found = []
        for k, p, way in ports(rest):
            back = REACH - (P - p) @ way
            r = np.linalg.norm(np.cross(P - p, way), axis=1)
            over = np.where(back < -.3, r + 1, r - np.interp(back, d, q)) * ~((r < ESCAPE) & (back < REACH + 3))
            n = np.argmax(over)
            if (over > 0).sum() <= 3:
                return None
            found.append((over[n], f"{k}: " + (f"{-back[n]:.0f} m of hull stand in front of its collar" if back[n] < -.3 else f"{back[n]:.0f} m behind it the hull reaches {r[n]:.0f} m out, not {np.interp(back[n], d, q):.0f}")))
        return min(found)[1] if found else "it has no port"
    with np.load(kept[home], allow_pickle=True) as H:
        other, mine = H["P"], H["W"][0]
    spots, lie = berths(rest, out, mine)
    groups = defaultdict(list)
    for name, at, way in spots:                                        # the berth in which its own ship would lie at this collar
        near = [n for n, M in lie.items() if any(np.linalg.norm(M[:3, :3] @ p + M[:3, 3] - at) < 3 for _, p, _ in ports(mine))]
        groups[near[0] if near else ""].append((name, at, way))
    why = []
    for n in sorted(groups.keys() & lie.keys()):                       # berths without a collar are for shuttlecraft, inside
        words = []
        for name, at, way in groups[n]:
            A = np.concatenate([P] + [other @ M[:3, :3].T + M[:3, 3] for m, M in lie.items() if m != n])
            count, word = strays((A - at) @ way, np.linalg.norm(np.cross(A - at, way), axis=1))
            if count <= 3:
                break
            words.append((count, f"{name}: {word}"))
        else:
            why.append(f"berth {n}, " + min(words)[1])
    return "; ".join(why) or None if groups.keys() & lie.keys() else "no collar where its own ship lies"


def try_pair(job):
    station, ship, home, full, kept = job
    with np.load(kept[station], allow_pickle=True) as S, np.load(kept[ship], allow_pickle=True) as V:
        hull, B, (rest, out), mine = S["P"], V["P"], S["W"], V["W"]
    other = np.zeros((0, 3)), {}
    if home:
        with np.load(kept[home], allow_pickle=True) as H:
            other = H["P"], H["W"][0]
    spots, lie = berths(rest, out, other[1])
    if full:                                                           # its own ship lies in every starship berth but the one that is tried
        beside = [other[0] @ M[:3, :3].T + M[:3, 3] for n, M in lie.items() if f"Berth_{n}" in {k[:8] for k in rest}]
    best = None
    for name, at, way in spots:
        A = hull
        if full:
            A = np.concatenate([hull] + [P for P in beside if np.linalg.norm(P - at, axis=1).min() > 15])
        for k, p, d in ports(mine[0]):
            got = mate(A, at, way, B, p, d, [g for g in GAPS if not best or g < best[0]] or [0])
            if got and (not best or got[0] < best[0]):
                best = (got[0], k, name, got[1])
            if best and best[0] == 0:
                return station, ship, best
    return station, ship, best


def sample(a):
    path, kept = a
    rest, out, P = model(path)
    W = np.empty(2, object)
    W[:] = rest, out
    np.savez(kept, P=P.astype("f4"), W=W)


def find(names, ships):
    out = []
    for n in names:
        folder = n if n in HOME else next((k for k, v in HOME.items() if v == n), None)
        path = os.path.join(ROOT, folder, (folder.replace("-", "_") if ships else HOME[folder]) + ".glb") if folder else os.path.abspath(n)
        if not os.path.exists(path):
            sys.exit(f"no such {'ship' if ships else 'station'}: {n}")
        out.append(path)
    return out


def meet(job):
    a, b, kept = job
    with np.load(kept[a], allow_pickle=True) as A, np.load(kept[b], allow_pickle=True) as B:
        P, V, Q, W = A["P"], A["W"][0], B["P"], B["W"][0]
    best = None
    for n, p, d in ports(V):
        for m, q, e in ports(W):
            got = mate(P, p, d, Q, q, e, [g for g in (0, 3, 6, 9, 12) if not best or g < best[0]] or [0])
            if got and (not best or got[0] < best[0]):
                best = (got[0], n, m, got[1])
    return a, b, best


if __name__ == "__main__":
    asked = {"--ship": [], "--station": [], "--full": [], "--pairs": [], "--meet": []}
    key, given = None, set()
    for a in sys.argv[1:]:
        if a in ("--farm", "--there", "--here"):
            continue
        key = a if a in asked else key
        given.add(key)
        if a not in asked:
            if not key:
                sys.exit(__doc__)
            asked[key].append(a)
    alone = not given & {"--pairs", "--meet"}
    ships = [] if alone and "--station" in given and "--ship" not in given else find(asked["--ship"] or HOME, True)
    stations = [] if "--meet" in given or alone and "--ship" in given and "--station" not in given else find(asked["--station"] or HOME, False)
    full = find(asked["--full"], True)
    name = lambda p: os.path.basename(p)[:-4]                          # noqa: E731
    bad = tried = 0
    with tempfile.TemporaryDirectory() as tmp:
        homes = {s: full[0] if full else next((os.path.join(ROOT, k, k.replace("-", "_") + ".glb") for k, v in HOME.items() if s.endswith(v + ".glb")), None) for s in stations}
        for s in stations:
            if alone and not homes[s]:
                sys.exit(f"{s}: name the ship that lies in its berths with --full")
        others = find(HOME, True) if "--meet" in given else []
        models = dict.fromkeys(ships + stations + others + [h for h in homes.values() if h])
        import farm
        if not farm.there() and "--here" not in sys.argv and ({"--farm", "--there"} & set(sys.argv) or len(models) > 4):
            sys.exit(farm.command("tools/docking.py", [a for a in sys.argv[1:] if a != "--farm"], False, also=models))
        kept = {p: os.path.join(tmp, f"{i}.npz") for i, p in enumerate(dict.fromkeys(ships + stations + others + [h for h in homes.values() if h]))}
        with ProcessPoolExecutor(int(os.environ["FARM_THREADS"]) if farm.there() else 3) as pool:
            list(pool.map(sample, kept.items()))
            if alone:
                jobs = [(p, p in ships, homes.get(p), kept) for p in stations + ships]
                for (p, *_), why in zip(jobs, pool.map(space, jobs)):
                    known = os.path.normpath(p).startswith(os.path.normpath(ROOT)) and KNOWN.get(name(p))
                    tried += 1
                    bad += bool(why) != bool(known)
                    print(("FAILS  " if not known else "KNOWN  ") + f"{name(p)}: {why}" + f" ({known})" * bool(known) if why else f"PASSES {name(p)}" + ", so take it off KNOWN" * bool(known), flush=True)
            elif "--meet" in given:
                for a, b, best in pool.map(meet, [(a, b, kept) for a in ships for b in dict.fromkeys(others + [a])]):
                    tried += 1
                    bad += not best
                    print(f"MEETS  {name(a)} and {name(b)}: {best[1]} to {best[2]}, {best[0]} m apart, turned {best[3]} degrees" if best else f"FAILS  {name(a)} and {name(b)}", flush=True)
            else:
                for s, v, best in pool.map(try_pair, [(s, v, homes[s], bool(full), kept) for s in stations for v in ships]):
                    tried += 1
                    bad += not best or best[0] > REACH
                    word = "DOCKS " if best and best[0] <= REACH else "FAILS "
                    print(word, name(v), "at", name(s), f"{best[1]} to {best[2]}, {best[0]} m apart, turned {best[3]} degrees" if best else f"not even {GAPS[-1]} m out", flush=True)
    print(f"DOCKING {tried} tried, {bad} " + ("fail without being known, or are known and pass" if alone else "fail"))
    sys.exit(bool(bad))
