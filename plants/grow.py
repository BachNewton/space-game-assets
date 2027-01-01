"""Grows a plant bud by bud, year by year.  python grow.py <shape>   prints what came out of it

Each year: every bud gets the light that the leaves above let through. The light of a branch decides how much sap it is fed, and its main shoot and side
shoots share that (Borchert and Honda's rule, as in Palubicki and others, "Self-organizing tree models", 2009). Fed buds grow shoots that bend toward the light. Every leaf adds a strand of wood to
all the stems under it. Branches in deep shade die, and a gardener cuts what hangs too low, grows too far or rubs. What was cut leaves a scar.

Axes: x, y on the ground, z up, meters, origin at the foot of the stem.
"""
import math
import sys

import numpy as np

import kinds

CELL = .11
TELL = __name__ == "__main__"
unit = lambda v: v / max(1e-9, math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]))     # noqa: E731
UP = np.array((0, 0, 1.0))


def turn(v, axis, a):
    """v turned by a radians about a unit axis."""
    c, s = math.cos(a), math.sin(a)
    return v * c + np.cross(axis, v) * s + axis * (axis @ v) * (1 - c)


class Plant:
    def __init__(s, kind, seed, light=(0, 0, 1), years=None):
        s.k, s.rng, s.light = kind, np.random.default_rng(seed), unit(np.array(light, float))
        s.pos, s.up, s.main, s.side, s.born, s.dir, s.plane, s.area, s.state = [], [], [], [], [], [], [], [], []   # state: 0 alive, 1 dead and still there, 2 gone
        s.hand, s.scars, s.stem = [], [], set()
        s.order, s.starts, s.fork = [], [0], set()                     # order: 0 a stem, 1 a limb, 2 a branch on it; starts: where each stem begins
        s.add(-1, np.zeros(3), unit(np.array((.02, .01, 1))), unit(np.array((1, .3, 0))), 0, 1, False)
        if kind.get("stems", 1) > 1:
            n, turn_ = kind["stems"], s.rng.uniform(0, 6.28)
            for i in range(n):
                a = turn_ + i * 2 * math.pi / n + s.rng.uniform(-.35, .35)
                lean = math.radians(kind["splay"] * s.rng.uniform(.6, 1.25))
                d = unit(np.array((math.cos(a) * math.sin(lean), math.sin(a) * math.sin(lean), math.cos(lean))))
                p = s.pos[0] + UP * kind["fork"] * .25 * i
                at = 0
                for j in range(4):
                    p = p + d * kind["fork"] / 4
                    at = s.add(at, p, d, unit(np.cross(d, (.3, 1, 0))), 0, 1, i > 0 and j == 0)
                    s.order[at] = 0
                    if j == 0:
                        s.starts.append(at) if i else None
            s.fork = {0}
        s.years = years or kind["years"]
        for y in range(1, s.years + 1):
            s.year(y)

    def add(s, parent, pos, d, plane, year, hand, lateral):
        i = len(s.pos)
        s.pos.append(pos), s.up.append(parent), s.main.append(-1), s.side.append([]), s.born.append(year), s.dir.append(d), s.plane.append(plane)
        s.area.append(3e-6), s.state.append(0), s.hand.append(hand)
        s.order.append(s.order[parent] + bool(lateral) if parent >= 0 else 0)
        if parent >= 0:
            if lateral:
                s.side[parent].append(i)
            else:
                s.main[parent] = i
        return i

    # ------------------------------------------------------------ light
    def shade(s, year):
        k = s.k
        P = np.array([p for p, b, st in zip(s.pos, s.born, s.state) if b == year - 1 and st == 0])
        s.o = np.array((-3.6, -3.6, -.5))
        n = (66, 66, 74)
        G = np.zeros(n)
        if len(P):
            np.add.at(G, tuple(np.clip(((P - s.o) / CELL).astype(int), 0, np.array(n) - 1).T), 1)
        S = np.zeros(n)
        tilt = -s.light[:2] / s.light[2]                                # shade falls away from the lamps
        from scipy.ndimage import uniform_filter
        for q in range(0, k["shade_deep"]):
            B = uniform_filter(G, (2 * q + 1, 2 * q + 1, 1), mode="constant") * (2 * q + 1) ** .8 if q else G
            B = np.roll(B, (round(tilt[0] * q), round(tilt[1] * q)), (0, 1))
            S[:, :, :n[2] - q] += k["shade"] * k["shade_fall"] ** -q * B[:, :, q:] * (.5 if q == 0 else 1)
        near = uniform_filter(G, 7, mode="constant")                    # light from the walls and the far lamps reaches what stands free on a side
        s.lit = (1 - k["side_light"]) * np.exp(-S) + k["side_light"] * np.exp(-k["side_shade"] * near)
        S = -np.log(s.lit)
        s.S, s.g = S, np.stack(np.gradient(uniform_filter(S, 3)), -1)

    def at(s, p):
        return tuple(np.clip(((p - s.o) / CELL).astype(int), 0, np.array(s.S.shape) - 1))

    # ------------------------------------------------------------ one year
    def year(s, y):
        k, rng = s.k, s.rng
        s.shade(y)
        n = len(s.pos)
        Q, size, buds, fresh = np.zeros(n), np.zeros(n), {}, np.array(s.born)
        for i in range(n - 1, -1, -1):                                 # children come after their parents, so this runs from the tips down
            if s.state[i]:
                continue
            young = s.born[i] >= y - 2
            b = []
            if s.main[i] < 0 and s.born[i] >= y - 3:
                b.append("end")
            if young and not s.side[i] and i and not (s.born[i] == y - 2 and rng.random() < .8):
                b.append("side")
            if b:
                buds[i] = b
                q = math.exp(-s.S[s.at(s.pos[i])])
                Q[i] += q * len(b)
            size[i] += 1
            p = s.up[i]
            if p >= 0:
                Q[p] += Q[i]
                size[p] += size[i]
                fresh[p] = max(fresh[p], fresh[i])
        if y > 4:
            s.die(Q, size, fresh, y)
        early = min(1, max(0, (6 - y) / 4))
        V, feed = np.zeros(n), k["feed"] * (1 - early) + k["feed_young"] * early
        V[0] = (k["feed"] * (1 - early) + k["feed_young"] * early) * Q[0]
        want = k["full"] * (y / k["years"]) ** 1.7                     # as many leaves as roots in a bed of this size can feed
        V[0], fed = 1, []
        leader = s.stem
        for i in s.starts:
            while i >= 0:
                leader.add(i)
                i = s.main[i] if s.main[i] >= 0 and not s.state[s.main[i]] else -1
        young = min(1, max(0, (k["clear_year"] - y) / 4))
        for i in range(n):
            if s.state[i] or V[i] <= 0:
                continue
            lit = math.exp(-s.S[s.at(s.pos[i])])
            b = buds.get(i, ())
            m = s.main[i] if s.main[i] >= 0 and not s.state[s.main[i]] else -1
            side = [c for c in s.side[i] if not s.state[c]]
            qm = Q[m] if m >= 0 else lit if "end" in b else 0
            qs = sum(Q[c] for c in side) + (lit if "side" in b else 0)
            L = k["leader"] + (k["leader_young"] - k["leader"]) * young * (i in leader)
            L = .5 if i in s.fork else L
            whole = L * qm + (1 - L) * qs
            if whole <= 0:
                continue
            vm, vs = V[i] * L * qm / whole, V[i] * (1 - L) * qs / whole
            if m >= 0:
                V[m] = vm
            elif "end" in b:
                fed.append((i, vm, False))
            for c in side:
                V[c] = vs * Q[c] / qs if qs else 0
            if "side" in b:
                fed.append((i, vs, True))
        need = k["least"] * rng.uniform(.4, 1.3, len(fed))             # a bud that gets less than this stays asleep
        share = np.array([v for _, v, _ in fed]) * rng.uniform(.75, 1.25, len(fed))
        lo, hi = 0, feed * Q[0] * 4
        for _ in range(40):                                            # how much sap makes that many leaves
            sap = (lo + hi) / 2
            v = np.minimum(share * sap, k["longest"])
            lo, hi = (sap, hi) if (v + 1.5 * (v < 4))[v >= need].sum() < want else (lo, sap)
        sap = max(k["longest"] * .7, sap) if y <= 2 else min(sap, feed * Q[0])
        for (i, _, lateral), v, m in zip(fed, share * sap, need):
            if i in leader and not lateral:
                v = max(v, k["longest"] * .95 * young)
            if v >= m:
                s.shoot(i, v, y, lateral)
        s.gardener(y)
        s.thicken()
        if TELL:
            a = [i for i in range(len(s.pos)) if s.state[i] == 0]
            print(y, 'nodes', len(a), 'leaves', sum(s.born[i] == y for i in a), 'shoots', sum(s.main[i] < 0 for i in a), 'light %.1f sap %.1f' % (Q[0], sap), 'top %.2f' % max(s.pos[i][2] for i in a), 'scars', len(s.scars))

    def shoot(s, i, v, y, lateral):
        k, rng = s.k, s.rng
        n = max(1, min(int(v + rng.random()), k["longest"]))
        if n < 4 and rng.random() < .75:                                # a short shoot still carries a full set of leaves
            n += int(rng.integers(1, 4))
        d, plane = s.dir[i], s.plane[i]
        opposite, spiral = k["leaves"] == "opposite", k["leaves"] == "spiral"
        for hand in ((1, -1) if lateral and opposite else (s.hand[i],)):
            e, pl = d, plane
            if lateral:
                a = math.radians(rng.normal(k["branch_angle"], k["angle_spread"]))
                e = unit(d * math.cos(a) + plane * hand * math.sin(a))
                pl = np.cross(np.cross(d, plane), e)
            q, h, length = i, s.hand[i], k["internode"] * min(1, .55 + n / 9) * rng.uniform(.85, 1.15)
            p = s.pos[i]
            for j in range(n):
                g = s.g[s.at(p)]
                size = math.sqrt(g @ g)
                away = -g / size * min(1, size * 3) if size > 1e-6 else 0 * g
                stake = k.get("stake", .30) * max(0, 1 - y / k["clear_year"]) if not lateral and i in s.stem else 0
                e = unit(e + stake * UP + k["to_light"] * (.65 * away + .22 * s.light) * .5 + k["to_up"] * UP * (1 - abs(e[2])) + k["wander"] * rng.normal(size=3))
                if k.get("weep") and s.order[q] + (lateral and j == 0) > 1:    # thin branches hang
                    e = unit(e - UP * k["weep"] * (1 + e[2]) * (.25 + .08 * j))
                h = -h
                pl = pl - e * (pl @ e)
                pl = unit(pl)
                if spiral or (opposite and j):
                    pl = turn(pl, e, math.radians(137.5 if spiral else 90))
                elif not opposite:                                     # a flat spray rolls until it lies level
                    flat = np.cross(e, UP)
                    level = math.sqrt(flat @ flat)
                    if level > .35:
                        flat = unit(flat) * (1 if flat @ pl >= 0 else -1)
                        pl = unit(pl + .12 * level * flat)
                    else:
                        pl = turn(pl, e, rng.normal(.35, .25))
                z = unit(e + pl * h * math.tan(math.radians(k["zigzag"])))
                step = length * (.55 + .45 * min(1, (j + 1) / 3)) * (1 if j < n - 2 else .8)
                p = p + z * step
                q = s.add(q, p, e, pl, y, h, lateral and j == 0)

    # ------------------------------------------------------------ loss
    def below(s, i):
        out, todo = [], [i]
        while todo:
            j = todo.pop()
            if s.state[j] == 2:
                continue
            out.append(j)
            todo += s.side[j] + ([s.main[j]] if s.main[j] >= 0 else [])
        return out

    def remove(s, i, year, cut):
        p = s.up[i]
        r = math.sqrt(s.area[i] / math.pi)
        d = s.pos[i] - s.pos[p]
        for j in s.below(i):
            s.state[j] = 2
        if cut is not None and r > .0035:
            s.scars.append(dict(node=p, dir=unit(d), r=r, year=year, cut=cut))

    def die(s, Q, size, fresh, y):
        k = s.k
        for i in range(1, len(s.pos)):
            if i in s.stem and len(s.starts) > 1:
                continue
            if not s.state[i] and fresh[i] < y - k["bare"]:            # wood that has made no leaves for some years
                s.wither(i, y)
                continue
            if s.state[i] or size[i] < 3 or Q[i] / size[i] >= k["shed"] * min(1, (y - 3) / 5) or s.main[s.up[i]] == i and s.born[i] != s.born[s.up[i]] and s.area[i] > 2e-4:
                continue
            if s.main[s.up[i]] == i and s.born[i] == s.born[s.up[i]]:
                continue                                              # a branch dies back to where it or a year of it began
            s.wither(i, y)

    def wither(s, i, y):
        r = math.sqrt(s.area[i] / math.pi)
        if r < .006 and s.rng.random() < s.k["keep_dead"]:
            for j in s.below(i):
                s.state[j] = 2 if s.born[j] >= y - 1 else max(1, s.state[j])     # its last thin shoots break off first
        else:
            s.remove(i, y, r >= .012)

    def gardener(s, y):
        k = s.k
        low = k["clear"] * min(1, max(0, (y - 2) / (k["clear_year"] - 2)))
        trunk = []
        for i in s.starts:
            while i >= 0 and s.state[i] == 0:
                trunk.append(i)
                i = s.main[i]
        on = set(trunk)
        for i in trunk:
            if s.pos[i][2] < low * .96:
                for c in s.side[i]:
                    if s.state[c] != 2 and c not in on and (y >= 4 or s.rng.random() < .4):
                        s.remove(c, y, True)
        if y >= 5:                                                     # thinning: limbs, and the branches on them, get room
            for i in s.starts:
                s.thin(i, k["room"], y)
        far = s.rng.uniform(.86, 1.04, 97)
        mx, my = .12 * s.light[:2] / s.light[2] * k["top"] * .7
        beyond = lambda p, f: (p[2] / k["top"]) > f * (1 - .30 * ((p[0] - mx) ** 2 + (p[1] - my) ** 2) / k["wide"] ** 2) or math.hypot(p[0] - mx, p[1] - my) > f * k["wide"]     # noqa: E731
        if y >= 3:
            for i in range(len(s.pos)):
                if s.state[i] or i in on and s.pos[i][2] < k["top"] * .9:
                    continue
                p = s.pos[i]
                if (p[2] < low * .97 and s.born[i] >= y - 1) or beyond(p, far[i % 97]):
                    for _ in range(int(s.rng.integers(0, 9))):           # back to a side shoot or bud well inside, never clipped like a hedge
                        if s.up[i] > 0 and s.up[i] not in on and s.main[s.up[i]] == i and s.area[s.up[i]] < 2e-4:
                            i = s.up[i]
                    if s.up[i] >= 0 and s.state[i] == 0:
                        s.remove(i, y, True)

    def thin(s, start, room, year):
        """Along a stem, takes out every side branch of three years or more that crowds a thicker one on the same side of it."""
        kept, i, far = [], start, 0.
        side = []
        while i >= 0 and s.state[i] == 0:
            side += [(s.area[c], far, c) for c in s.side[i] if s.state[c] == 0 and c not in s.starts]
            n = s.main[i]
            far += math.dist(s.pos[i], s.pos[n]) if n >= 0 else 0
            i = n
        for a, at, c in sorted(side, reverse=True):
            d = s.pos[c] - s.pos[s.up[c]]
            if s.born[c] <= year - 3 and any(abs(at - q) < room * (1.5 if d @ e > 0 else .6) for q, e in kept):
                s.remove(c, year, True)
                continue
            kept.append((at, d))
            if a > 1.2e-4:
                s.thin(c, room * .62, year)

    def thicken(s):
        n = len(s.pos)
        y = s.born[-1]
        c = np.zeros(n)
        for i in range(n - 1, 0, -1):
            if s.state[i]:
                continue
            c[i] += s.born[i] == y
            c[s.up[i]] += c[i]
        for i in range(n):
            if not s.state[i]:
                s.area[i] += s.k["ring"] * c[i]

    def spurs(s):
        """Buds along older twigs that wake where light still reaches them: two to four leaves on a short shoot."""
        k, rng, y = s.k, s.rng, s.years
        s.shade(y + 1)
        for i in range(1, len(s.pos)):
            if s.state[i] or not y - 5 <= s.born[i] < y or s.side[i] or s.main[i] < 0 or s.area[i] > 7e-5:
                continue
            if rng.random() < k["spur"] * min(1, math.exp(-s.S[s.at(s.pos[i])]) / .35):
                s.shoot(i, rng.uniform(.5, 2.2), y, True)

    def strip(s):
        """The gardener's last round: thin branches that are long and nearly bare come off, first of all where people walk."""
        n, y = len(s.pos), s.years
        leaf, long = np.zeros(n), np.zeros(n)
        for i in range(n - 1, 0, -1):
            if s.state[i]:
                continue
            leaf[i] += s.born[i] == y
            long[i] += math.dist(s.pos[i], s.pos[s.up[i]])
            leaf[s.up[i]] += leaf[i]
            long[s.up[i]] += long[i]
        for i in range(1, n):
            if s.state[i] or s.area[i] > 8e-5 or long[i] < .16:
                continue
            want = np.interp(s.pos[i][2], [s.k["clear"] + .5, s.k["clear"] + 1.6], [s.k["bare_low"], s.k["bare_high"]])
            if leaf[i] < want * long[i]:
                s.remove(i, y, True)
        leaf[:] = 0
        for i in range(n - 1, 0, -1):
            if not s.state[i]:
                leaf[i] += s.born[i] == y
                leaf[s.up[i]] += leaf[i]
        for i in range(1, n):                                          # and no branch stays that carries nothing any more
            if not s.state[i] and not leaf[i]:
                s.remove(i, y, True)
        left = np.zeros(n)                                             # a dead twig breaks off short
        for i in range(1, n):
            if s.state[i] == 1:
                p = s.up[i]
                d = math.dist(s.pos[i], s.pos[p])
                left[i] = (left[p] if s.state[p] == 1 else s.rng.uniform(.015, .08)) - d
                if left[i] < 0:
                    s.remove(i, y, None)

    def sag(s, t):
        """Branches rise as they grew; only what is thin gives way under its own weight, more with each part of its length, until it hangs."""
        old, n = t["pos"].copy(), len(t["pos"])
        by, head = np.zeros(n), np.zeros((n, 3))
        for i in range(1, n):
            p = t["up"][i]
            step = old[i] - old[p]
            far = math.sqrt(step @ step)
            if t["stem"][i] or far < 1e-9:
                t["pos"][i] = t["pos"][p] + step
                continue
            d = step / far
            level = d * (1, 1, 0)
            head[i] = unit(.85 * head[p] + .15 * level if head[p].any() else level + 1e-6)
            by[i] = min(by[p] + s.k["sag"] * far * min(1, .0024 / t["r"][i]) ** 1.5, max(0, math.radians(168) - math.acos(max(-1, min(1, d[2])))))
            over = np.cross(UP, head[i])
            t["pos"][i] = t["pos"][p] + turn(d, over, by[i]) * far
            t["dir"][i], t["plane"][i] = turn(t["dir"][i], over, by[i]), turn(t["plane"][i], over, by[i])

    def finish(s):
        """Arrays of what is there at the end."""
        s.spurs()
        s.strip()
        for i in range(1, len(s.pos)):                                 # no shoot stands above this: the ceiling
            if not s.state[i] and s.pos[i][2] > s.k.get("cap", 99):
                s.remove(i, s.years, None)
        keep = [i for i in range(len(s.pos)) if s.state[i] != 2]
        new = {i: j for j, i in enumerate(keep)}
        out = dict(pos=np.array([s.pos[i] for i in keep]), up=np.array([new.get(s.up[i], -1) for i in keep]), born=np.array([s.born[i] for i in keep]),
                   dir=np.array([s.dir[i] for i in keep]), plane=np.array([s.plane[i] for i in keep]), hand=np.array([s.hand[i] for i in keep]),
                   r=np.sqrt(np.array([s.area[i] for i in keep]) / math.pi), dead=np.array([s.state[i] == 1 for i in keep]), year=s.years)
        out["stem"] = np.array([i in s.stem for i in keep])
        r = out["r"]
        for j in range(len(keep) - 1, 0, -1):                          # a stem is never thinner than what it carries
            p = out["up"][j]
            r[p] = max(r[p], r[j] * 1.004)
        if s.k.get("sag"):
            s.sag(out)
        out["leaf"] = (out["born"] == s.years) & ~out["dead"]
        out["lit"] = np.array([math.exp(-s.S[s.at(s.pos[i])]) for i in keep])
        out["scars"] = [dict(q, node=new[q["node"]]) for q in s.scars if q["node"] in new]
        return out


def grow(shape):
    q = kinds.SHAPES[shape]
    return Plant(dict(kinds.of(shape), years=q.get("years") or kinds.of(shape)["years"]), q["seed"], q["light"]).finish()


def draw(t, path, size=900):
    """A quick picture of the bare skeleton from the front and the side, leaves as dots."""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (size * 2, size), (200, 205, 210))
    d = ImageDraw.Draw(im)
    f = size / 6.2
    for side in (0, 1):
        X = lambda p: (size * (side + .5) + p[side] * f, size - 20 - p[2] * f)     # noqa: E731
        for i in np.argsort(-t["r"]):
            if t["up"][i] >= 0:
                d.line([X(t["pos"][t["up"][i]]), X(t["pos"][i])], fill=(170, 60, 40) if t["dead"][i] else (60, 50, 42), width=max(1, round(2 * f * t["r"][i])))
        if side:
            for p in t["pos"][t["leaf"]]:
                x, y = X(p)
                d.rectangle([x - 2, y - 2, x + 3, y + 3], fill=(60 + int(p[0] * 20) % 30, 110 + int(p[2] * 40) % 40, 50))
    im.save(path)


if __name__ == "__main__":
    t = grow(sys.argv[1])
    p = t["pos"]
    low = p[t["leaf"]]
    print(f"{len(p)} nodes, {t['leaf'].sum()} leaves, {t['dead'].sum()} dead, {len(t['scars'])} scars; height {p[:, 2].max():.2f}, x {p[:, 0].min():.2f} to {p[:, 0].max():.2f}, y {p[:, 1].min():.2f} to {p[:, 1].max():.2f}, "
          f"lowest leaf {low[:, 2].min():.2f}; stem {2000 * t['r'][0]:.0f} mm")
    if len(sys.argv) > 2:
        draw(t, sys.argv[2])
