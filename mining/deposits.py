"""Builds the places where a raw material is found: 13 materials, in the ground and in an asteroid, each whole, half mined and used up.

    python ../trade/make.py deposits [copper_ground_half ...]

Origin at ground level below the middle, front along -Y. The rock goes on for 0.45 m below the origin, so it can stand on ground that isn't flat.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "trade"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
LO, HI, CELL = (-1.75, -1.35, -.45), (1.75, 1.45, 1.55), .0195          # what is built, and how finely
ORES = "carbon copper deuterium field_crystal gold ice iron platinum quartz rare_earths sulfur titanium uranium".split()
ALL = [f"{o}_{p}_{s}" for o in ORES for p in ("ground", "asteroid") for s in ("whole", "half", "empty") if (o, p) != ("sulfur", "asteroid")]      # no asteroid holds sulfur
if "--list" in sys.argv:
    sys.exit(print(*ALL))


def geology_seed(ore, place):
    return 11 + 17 * ORES.index(ore) + (900 if place == "asteroid" else 0)


def split(name):
    place, state = name.split("_")[-2:]
    ore = name[:-len(place) - len(state) - 2]
    return dict(ore=ore, place=place, state=state, form="deposit", seed=geology_seed(ore, place))


import geology  # noqa: E402
if "--grids" in sys.argv:                                              # before Blender: the rock's shape as numbers, on the graphics card in a second instead of minutes
    import numpy as np
    import torch
    with torch.no_grad():
        for name in sys.argv[sys.argv.index("--grids") + 1:]:
            g = [torch.tensor((l + np.arange(max(int(np.ceil((h - l) / CELL)) + 1, 4)) * CELL).astype(np.float32), device="cuda") for l, h in zip(LO, HI)]
            P = torch.stack(torch.meshgrid(*g, indexing="ij"), -1)
            D = torch.cat([geology.ground(q, split(name)) for q in P.reshape(-1, 3).split(400_000)])
            np.save(os.path.join(os.environ["TRADE_TMP"], name + ".npy"), D.reshape(P.shape[:3]).cpu().numpy())
    sys.exit()
import kit  # noqa: E402
from kit import *  # noqa: E402,F403

HERE = os.path.dirname(os.path.abspath(__file__))


def chunk(p, at, size, seed, mat_, cell=None, flat=True):
    """A broken piece of rock, lying on its largest side."""
    rng = np.random.default_rng(seed)
    e = size * rng.uniform(.62, 1.0, 3) / 2
    e[2] *= .8

    def f(P):
        d = geology.convex(P, (0, 0, 0), e, seed, 12)
        return d - size * .020 * noise.fbm(P / (size * .28), 1, 3, seed)
    cell = cell or size / 15
    m = T(*at) @ Matrix.Rotation(rng.uniform(0, TAU), 4, "Z") @ Matrix.Rotation(rng.uniform(-.25, .25), 4, "X")
    V, F = surface(f, -e * 1.35, e * 1.35, cell)
    low = np.sort(V[:, 2])[max(0, len(V) // 30)]
    if flat:
        V = V - np.array([0, 0, low])
    return p.faces(V, F.tolist(), mat_, m)


def crystal(p, at, way, r, L, mat_, seed, cut=None, root=None):
    """A six-sided crystal with a slanted point, or broken off at `cut` of its length. root: what clouds its lower part, if it is clear."""
    rng = random.Random(seed)
    m = along(at, Vector(at) + Vector(way)) @ Matrix.Rotation(rng.uniform(0, TAU), 4, "Z")
    k = [r * rng.uniform(.80, 1.12) for _ in range(6)]
    traced = kit.S.specs[mat_].get("crystals")                             # bake.py works out what is seen inside each

    def remember(V, F):
        """The crystal as the planes that bound it."""
        if traced is None:
            return
        to = T(*p.ob.location) @ p.m @ m
        W, planes = [to @ Vector(v) for v in V], []
        mid = sum(W, Vector()) / len(W)
        for f in F:
            n = Vector()
            for a, b in zip(f, (*f[1:], f[0])):
                n += W[a].cross(W[b])
            n.normalize()
            n = n if n.dot(W[f[0]] - mid) > 0 else -n
            planes.append([round(x, 5) for x in (*n, max(n.dot(w) for w in W))])
        traced.append(dict(planes=planes, at=[round(x, 5) for x in to @ Vector()], way=[round(x, 5) for x in (to.to_3x3() @ Vector((0, 0, 1))).normalized()], L=round(L, 5), r=round(r, 5), cut=bool(cut), seed=seed))
    ring = lambda q, h: [(k[i] * q * math.cos(TAU * i / 6), k[i] * q * math.sin(TAU * i / 6), h) for i in range(6)]     # noqa: E731
    if cut:
        tilt = [rng.uniform(-.25, .25) * r for _ in range(6)]
        loops = [ring(1.0, 0), ring(.99, L * cut * .5), [(x, y, z + t) for (x, y, z), t in zip(ring(.97, L * cut), tilt)]]
        p.loft(loops, mat_, at=m)
        remember([v for ring_ in loops for v in ring_], [(i, (i + 1) % 6, (i + 1) % 6 + 12, i + 12) for i in range(6)] + [tuple(range(12, 18)), tuple(range(6))])
        return
    if root is not None and traced is None:
        p.loft([ring(.90, .001), ring(.86, L * .22), ring(.60, L * .36), ring(.22, L * .47)], root, at=m)
    h = L - r * rng.uniform(1.3, 1.9)
    apex = (rng.uniform(-.25, .25) * r, rng.uniform(-.25, .25) * r, L)
    top = [(x, y, z + rng.uniform(-.28, .28) * r) for x, y, z in ring(.95, h)]
    V = ring(1.0, 0) + top + [apex]
    F = [(i, (i + 1) % 6, (i + 1) % 6 + 6, i + 6) for i in range(6)] + [(6 + i, 6 + (i + 1) % 6, 12) for i in range(6)] + [tuple(range(6))[::-1]]
    vs = p.faces(V, F, mat_, m)
    remember(V, F)
    edges_ = [(m @ Vector(V[i]), m @ Vector(V[i + 6])) for i in range(6)]
    e = {q for v in vs for q in v.link_edges}
    bmesh.ops.bevel(p.bm, geom=list(e), offset=r * .025, segments=1, affect="EDGES")
    return edges_


def glow(p, edges_, r, lit):
    """A line of light along the part of a crystal where two faces meet that looks most to the front."""
    a, b = min(edges_, key=lambda e: e[0].y + e[1].y)
    p.tube([a.lerp(b, .22), a.lerp(b, .78)], r * .035, lit, 5)


def gem(ore):
    """What the crystals of an asset are made of. crystal() notes each of them in it."""
    m = mat("crystal", (.80, .84, .86) if ore == "quartz" else (.36, .20, .80), sort=ore)
    kit.S.specs[m].setdefault("crystals", [])
    return m


def leaves(g, V, N, ok, rng, n, most, apart, m):
    """Native metal: up to n small leaves on the points `ok` of a surface, none larger than `most`."""
    taken = []
    for i in rng.permutation(ok):
        if len(taken) >= n:
            break
        if any(np.linalg.norm(V[i] - V[j]) < apart for j in taken):
            continue
        taken.append(i)
        size = most * (.25 + .75 * rng.random() ** 2.2)
        at = along(V[i], Vector(V[i]) + Vector(N[i])) @ Matrix.Rotation(rng.uniform(0, TAU), 4, "Z") @ Matrix.Rotation(rng.uniform(-.2, .2), 4, "X")
        long = rng.uniform(.9, 1.7)
        ring = [(size * long * math.cos(a) * q, size * .55 * math.sin(a) * q2) for a, q, q2 in zip(np.linspace(0, TAU, 9, endpoint=False), rng.uniform(.55, 1.1, 9), rng.uniform(.5, 1.15, 9))]
        lift = rng.uniform(.0, size * .5, 9)
        g.loft([[(x * .8, y * .8, -size * .30) for x, y in ring], [(x, y, size * .10 + h) for (x, y), h in zip(ring, lift)], [(x * .55, y * .55, size * .28 + h * .7) for (x, y), h in zip(ring, lift)]], m, at=at)


def make(name):
    spec = split(name)
    ore, place, state = spec["ore"], spec["place"], spec["state"]
    Asset(name, os.path.join(HERE, "deposits", name + ".glb"), 4096, 0, 0, geology_seed(ore, place))
    rk = mat("rock", **spec)
    b = Part("Rock", sharp=180)
    f = lambda P: geology.ground(P.astype(np.float32), spec)           # noqa: E731
    grid = os.path.join(os.environ.get("TRADE_TMP", ""), name + ".npy")
    b.solid(np.load(grid) if os.path.exists(grid) else f, LO, HI, CELL, rk, keep=.16)
    bmesh.ops.delete(b.bm, geom=[q for q in b.bm.faces if all(v.co.z < -.44 for v in q.verts)], context="FACES")      # open below, where nobody sees it
    parts = loose(b.bm)
    for island in parts[1:]:                                           # crumbs that hang in the air
        bmesh.ops.delete(b.bm, geom=island, context="VERTS")
    V = np.array([v.co for v in b.bm.verts])
    rng = np.random.default_rng(spec["seed"])
    if state != "whole":                                               # broken rock that nobody took along
        r = Part("Rubble", sharp=180)
        pale = mat("rock", **dict(spec, form="piece", state="whole", fresh=True, ore="iron" if ore == "iron" else "ice" if ore in ("ice", "deuterium") else "none", host=geology.host(spec)[0]))
        rich = mat("rock", **dict(spec, form="piece", state="whole", fresh=True))
        for k in range({"half": 13, "empty": 22}[state] - (5 if place == "asteroid" else 0)):
            x, y = rng.uniform(-.2 if state == "half" else -.95, 1.15), rng.uniform(-1.15, -.45 if state == "half" else -.05)
            near = V[(np.hypot(V[:, 0] - x, V[:, 1] - y) < .06)]
            if len(near) == 0 and place == "ground":
                z = -.01
            elif len(near) == 0:
                z = -.01
            else:
                z = near[:, 2].max()
            if z > .55:
                continue
            size = float(rng.uniform(.06, .20) ** 1.0) * (.8 if k > 7 else 1)
            chunk(r, (x, y, z - size * .06), size, 100 + k + spec["seed"], rich if state == "half" and k % 3 == 0 else pale)
    if ore in geology.CRYSTALS and state != "nothing":
        quartz = ore == "quartz"
        c = Part("Crystals", sharp=20, dens=2.0)
        m = gem(ore)
        lit = None if quartz else mat("light", (.05, .03, .20), glow=.55, glow_color=(.20, .07, 1.0), label="Light_Crystal")
        at, size = np.array(geology.POCKET[0]), np.array(geology.POCKET[1])
        n = 150 if quartz else 44
        placed = 0
        for k in range(n * 3):
            if placed >= n:
                break
            d = rng.normal(size=3)
            d[1] = abs(d[1]) * .9 - .25                                # they grow on the back, floor and roof of the hollow
            d /= np.linalg.norm(d)
            t = np.linspace(.25, 1.5, 60)
            line = at + d * size * t[:, None]
            s = f(line)
            hit = np.nonzero(s < 0)[0]
            if not len(hit) or d[1] < -.35:
                continue
            q = line[hit[0]]
            way = at + np.array([0, -.28, .06]) - q
            way = way / np.linalg.norm(way) + rng.normal(size=3) * .28
            L = (.045 + .30 * rng.random() ** 2.6 if quartz else .10 + .30 * rng.random() ** 1.6) * (1.15 if d[2] < 0 else .9)
            gone = {"whole": 0, "half": .45, "empty": 1}[state]
            stub = rng.random() < gone or (state == "half" and q[0] > .12)
            if state == "empty" and L > (.20 if quartz else .14) and rng.random() < .6:
                continue                                               # lifted out whole
            r_ = L * (rng.uniform(.14, .22) if quartz else rng.uniform(.12, .19))
            edges_ = crystal(c, q - way * L * .12, way, r_, L, m, k + 7, cut=rng.uniform(.18, .34) if stub else None)
            if lit is not None and not stub:
                glow(c, edges_, r_, lit)
            placed += 1
    native = dict(gold=((1.0, .68, .22), 170, .015), platinum=((.74, .72, .68), 90, .013), copper=((.93, .42, .24), 60, .016)).get(ore)
    if native and state != "empty":                                    # the metal itself, grown in the vein: thin leaves and wires that catch the light
        color, n, most = native
        g = Part("Native", sharp=60)
        m = mat("metal", color, rough=.22, tarnish=.0 if ore == "gold" else .25)
        b.bm.normal_update()
        N = np.array([v.normal for v in b.bm.verts])
        v_ = geology.vein(V.astype(np.float32), spec)
        ok = np.nonzero((v_ > .75) & (V[:, 2] > .08) & (N[:, 1] < .35))[0]
        leaves(g, V, N, ok, rng, n, most, .022, m)
    # ore to aim at, collision
    w = geology.vein(V.astype(np.float32), spec) if ore not in geology.CRYSTALS else np.exp(-np.linalg.norm((V - np.array(geology.POCKET[0])) / np.array(geology.POCKET[1]), axis=1))
    b.bm.normal_update()
    N = np.array([v.normal for v in b.bm.verts])
    score = w * (N[:, 1] < -.3) * (V[:, 2] > .2) * (V[:, 2] < 1.4) + rng.uniform(0, .05, len(V))
    spots = []
    for i in np.argsort(-score):
        if score[i] > .5 and all(np.linalg.norm(V[i] - V[j]) > .35 for j in spots):
            spots.append(i)
        if len(spots) == 4:
            break
    if state != "empty":
        for k, i in enumerate(spots):
            mark(f"Ore_{k + 1:02d}", V[i], N[i] if abs(N[i][2]) < .95 else (0, -1, .2))
    front = V[(np.abs(V[:, 0]) < .25) & (V[:, 2] > .3) & (V[:, 2] < .8)]
    mark("Interact_01", (0, float(front[:, 1].min()) if len(front) else -.6, .6), (0, -1, 0))
    g = .62
    for ix in range(-3, 3):
        for iy in range(-3, 3):
            s = V[(V[:, 0] >= ix * g - .02) & (V[:, 0] < (ix + 1) * g + .02) & (V[:, 1] >= iy * g - .02) & (V[:, 1] < (iy + 1) * g + .02)]
            if len(s) > 12 and s[:, 2].max() > .06:
                top = s.copy()
                base = s.copy()
                base[:, 2] = -.45
                hull(np.concatenate([top, base]))
    kit.finish()


def loose(bm):
    """Groups of connected corners, largest first."""
    seen, out = set(), []
    for v in bm.verts:
        if v in seen:
            continue
        seen.add(v)
        todo, isle = [v], [v]
        while todo:
            for e in todo.pop().link_edges:
                for q in e.verts:
                    if q not in seen:
                        seen.add(q)
                        todo.append(q)
                        isle.append(q)
        out.append(isle)
    return sorted(out, key=len, reverse=True)


if __name__ == "__main__":
    kit.build([a for a in sys.argv if a in ALL] or ALL, make)
