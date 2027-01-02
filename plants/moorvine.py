"""The climber of the harbors.  python moorvine.py

It grows in many thin strands, and a strand that touches another grows together with it. From then on both share their water: one that stands in a dry place is fed by one that does not. Fruit sets only on such a joint, and each half of it comes from one of the two strands, so that no fruit has one color.
Its leaves are keeled like boats and slope toward the stem. Rain and dew run down them to the strand, and from there to all the others.
"""
import math

import numpy as np

import kinds
from mesh import Wood, norm
from paint import cells, fbm, mix, step
from worlds import Sheet, blade, bow, fold, patch, pipe, place, write


def paint():
    s = Sheet("moorvine")
    u, v = s.u, s.v                                                    # a leaf: u across it, v from its stalk to its tip
    big, mid, fine = fbm(u, v, 3, 3, 4, 3601), fbm(u, v, 12, 12, 4, 3602), fbm(u, v, 80, 80, 3, 3603)
    x = np.abs(2 * u - 1)
    edge = np.clip(np.sin(math.pi * np.clip(v, 0, 1) ** .80), 0, 1) ** .62 * (.95 + .03 * fbm(0 * u + .5, v, 1, 24, 2, 3610))
    rib = np.abs(((x * 5.2 + .10 * mid) % 1) - .5) * 2                 # veins run along it, as planks do
    for cell, top, line, dry in ((0, (.040, .062, .050), (.115, .125, .075), 0), (1, (.125, .088, .070), (.185, .140, .100), 0), (4, (.165, .112, .060), (.100, .066, .038), 1)):
        C = np.float32(top) * (1 + .22 * big + .24 * mid + .12 * fine)[..., None]
        vein = step(.13, .03, (1 - rib) * .5) * step(.02, .2, x)
        C = mix(C, line, .60 * vein)
        C = mix(C, np.float32(line) * 1.25, step(.060, .020, x))
        C = mix(C, (.150, .060, .040), .70 * step(.10, .0, edge - x) * (1 - dry))
        if dry:
            C = mix(C, (.06, .042, .028), .6 * step(.1, .6, mid + .4 * big))
        s.put(cell, C, (-.00016 * vein + .0007 * step(.07, .0, x) * (-1 if cell == 0 else 1)) + .00006 * mid, .34 + .14 * mid + .3 * (cell == 4), .05, (x < edge) & (v > .01))
    d1, d2, g = cells(u, v, 22, 14, 3620)                              # a rind: u round it, v from one end to the other, with a seam on both sides
    pore = step(.16, .0, d1)
    off = .012 * np.sin(v * 2 * math.pi * 3) + .010 * mid
    seam = step(.030, .008, np.minimum(np.abs(u - .5 + off), .5 - np.abs(u - .5) + off * 0))
    C = mix(np.float32((.190, .125, .054)) * (1 + .30 * big + .30 * mid)[..., None], np.float32((.095, .047, .042)) * (1 + .35 * mid + .2 * big)[..., None], step(.47, .53, u + off))
    C = mix(C, (.100, .110, .055), .65 * step(.55, .05, v + .25 * mid))
    C = mix(mix(C, C * .55, .8 * pore), (.120, .085, .050), .85 * seam)
    s.put(2, C, -.00022 * pore + .0008 * seam, .48 + .14 * mid + .3 * seam, .07)
    bark = fbm(u, v, 22, 4, 4, 3630)
    C = mix(np.float32((.112, .088, .060)) * (1 + .40 * bark)[..., None], (.055, .070, .042), .55 * step(-.1, .5, mid + .4 * big))
    s.put(3, C, .00040 * bark, .66 + .1 * mid, .03)
    s.put(7, mix(C * 1.25, (.145, .110, .075), .7 + 0 * u), .0005 * bark, .85, .03)
    C = mix(np.broadcast_to(np.float32((.240, .150, .080)), (*u.shape, 3)), (.10, .07, .05), step(-.1, .6, mid))       # fruit that has dried
    s.put(5, C * (1 + .2 * fine)[..., None], .0009 * mid, .8, .07)
    s.put(6, np.float32((.105, .125, .070)) * (1 + .20 * bark)[..., None], .00012 * bark, .45, .02)        # young shoots
    s.save()


def net(q):
    """Strands that go up, cross and grow together. Returns for each its points as x, z and the joints as places with the two strands."""
    rng = np.random.default_rng(q["seed"])
    n, W, H = q["strands"], q["wide"], q["high"]
    step_ = .05
    x = (np.arange(n) + .5) / n * W * .74 - W * .37 + rng.normal(0, .012, n)
    lines, drift, top = [[(a, .0)] for a in x], rng.normal(0, .25, n), H * rng.uniform(.72, 1.0, n)
    lead, hold, joints = np.zeros(n, int) - 1, np.zeros(n, int), []
    top[rng.integers(n)] = H
    for k in range(1, int(H / step_) + 1):
        z = k * step_
        for i in range(n):
            if z > top[i]:
                continue
            drift[i] = .80 * drift[i] + rng.normal(0, .20)
            x[i] += step_ * np.clip(drift[i] - .9 * x[i] / (W * .5) * (abs(x[i]) > W * .34), -1.1, 1.1)
            hold[i] -= 1
        for i in range(n):                                             # two that come close grow together for a hand's length, and part again
            for j in range(i + 1, n):
                if z < top[i] and z < top[j] and hold[i] <= 0 and hold[j] <= 0 and abs(x[i] - x[j]) < .055 and z > .18:
                    m = (x[i] + x[j]) / 2
                    joints.append((m, z, i, j))
                    a, b = (i, j) if x[i] <= x[j] else (j, i)
                    x[a], x[b] = m - .0045, m + .0045
                    drift[a], drift[b] = (-.75, .75) if rng.random() < .6 else (.75, -.75)
                    hold[i] = hold[j] = 7
        for i in range(n):
            if z <= top[i]:
                lines[i].append((x[i], z))
    return [np.array(p) for p in lines], joints


def grow(name, state, far):
    q, w = kinds.SHAPES[name], Wood()
    rng = np.random.default_rng(q["seed"] + 3)
    dry, slack = state == "dead", {"thirsty": .55, "dead": .9}.get(state, 0.)
    lines, joints = net(q)
    round_ = q.get("round")                                            # the radius of a post that it goes round, or nothing: then a flat net

    def at(x, z, off):
        x, z, off = np.broadcast_arrays(*(np.asarray(k, float) for k in (x, z, off)))
        if round_:
            a = x / round_
            r = round_ + off
            return np.stack([r * np.sin(a), -r * np.cos(a), z], -1)
        return np.stack([x, -off, z], -1)
    axis = lambda x: np.array((math.sin(x / round_), -math.cos(x / round_), 0)) if round_ else np.array((0, -1., 0))     # noqa: E731
    H = q["high"]
    for n, L in enumerate(lines):
        t = np.linspace(0, 1, len(L))
        fine = np.linspace(0, 1, max(4, len(L) // (2 if far else 1) * (1 if far else 2)))
        x, z = np.interp(fine, t, L[:, 0]), np.interp(fine, t, L[:, 1])
        if len(x) > 6:
            for _ in range(3):
                x[1:-1] = (x[:-2] + 2 * x[1:-1] + x[2:]) / 4
        life = L[-1, 1] / H
        r = (.0070 * life + .001) * (1 - z / (L[-1, 1] + .25)) ** .8 + .0014 * np.clip((1 - fine) / .06, .25, 1)
        off = .010 + .006 * np.sin(z * 9 + n * 2.1) + .004 * (n % 3)
        phase = (n * .37) % 1
        W = np.stack([.10 * z / H, 0 * z + .06, 0 * z + phase, 0 * z], 1)
        pipe(w, at(x, z, off), r, 7 if dry else 3, np.ones(3), W, 4 if far else 7, long=.15)
        young = z > L[-1, 1] - .22
        j = .16 + .06 * rng.random()
        side = 1
        while j < L[-1, 1] - .01:                                      # leaves, left and right in turn, closer toward the tip
            e, k = rng.normal(size=6), rng.random(5)
            near = j / L[-1, 1]
            gap = .050 * (1.15 - .55 * near)
            here = j
            j += gap * (1 + .25 * e[0])
            side = -side
            keep = .25 + .75 * np.clip((here - .12) / (.45 * H), 0, 1)           # bare below
            if k[0] > keep or dry and k[1] < .45:
                continue
            x0, o0 = np.interp(here, z, x), np.interp(here, z, off)
            foot, face = at(x0, here, o0), axis(x0)
            right = np.cross(face, (0, 0, 1.)) * side
            size = (.098 - .050 * np.clip((near - .80) / .2, 0, 1)) * (1 + .18 * np.clip(e[1], -1.5, 1.5)) * (1 - .12 * slack)
            way = norm(right * (.75 + .25 * e[2]) + face * (.62 + .30 * e[3]) + np.array((0, 0, .52 - .2 * e[4] * .5)))      # outward and up, so that water runs back to the stem
            low = np.array((0, 0, -1.)) * slack
            stalk = .022 + .012 * k[2]
            a = foot + way * stalk
            b = a + norm(way + (0, 0, .42) + 1.9 * low) * size
            mid_ = a + norm(way + (0, 0, -.12) + .2 * low) * size * .55
            wnd = np.array((.10 * here / H, .25, (phase + here) % 1, 0))
            pipe(w, np.array([foot, a]), (.0014, .0011), 7 if dry else 6, np.ones(3), wnd, 3, long=.05)
            m = 4 if far else 8
            t2 = np.linspace(0, 1, m)
            across = norm(np.cross(norm(face * .85 + np.array((0, 0, .75)) + .25 * e[5] * right), way))        # open toward the room, where the light is
            tint = np.ones(3) * (.72 + .28 * k[3]) * ((1, .94, .80) if state == "thirsty" else (1, 1, 1)) * (1 if near < .85 else 1.)
            blade(w, bow(a, b, mid_, m), size * .235 * (1 - .25 * slack) * np.ones(m), across, (4, 4) if dry else (0, 1), tint, wnd, .8, cup=(.62 + .35 * slack) * (1 - .35 * t2), cols=3 if far else 5, skins=1 if far else 2, wave=.10 * np.sin(t2 * 5 + e[0]))
    taken = []
    for c, (x, z, i, j) in enumerate(joints):                          # a joint swells, and bears
        e, k = rng.normal(size=5), rng.random(4)
        o0 = .014
        t = np.linspace(-1, 1, 4 if far else 9)
        mid_ = at(x + .003 * t, z + .038 * t, o0)
        pipe(w, mid_, .0012 + .0100 * np.cos(t * math.pi / 2) ** .9, 7 if dry else 3, np.ones(3) * .9, np.array((.1 * z / H, .05, .4, 0)), 5 if far else 9, long=.15)
        for s in ((-1, 1) if k[0] < .45 else (1,)):
            ripe = np.clip(1.25 - z / H * .9 + .2 * e[1], .35, 1)      # the lowest are the oldest
            face = axis(x)
            right = np.cross(face, (0, 0, 1.))
            long = (.056 + .040 * ripe) * (1 + .10 * e[2]) * (1 if s > 0 else .72) * (1 - .35 * dry) * (1 - .06 * slack)
            foot = at(x, z, o0 + .006)
            hang = foot + face * (.020 + .010 * k[1]) + right * s * (.010 + .018 * k[2]) + (0, 0, -.016)
            pipe(w, bow(foot, hang, foot + face * .018 + (0, 0, .004), 3 if far else 6), np.linspace(.0026, .0019, 3 if far else 6), 7 if dry else 3, np.ones(3), np.array((.1 * z / H, .15, k[3], 0)), 3 if far else 6)
            if dry and k[1] < .4 or any(np.linalg.norm(hang - f) < .055 for f in taken):
                continue
            taken.append(hang)
            down = norm(np.array((0, 0, -1.)) + .10 * e[3] * right + .10 * face)
            a, K = np.linspace(0, math.pi, 6 if far else 15), 6 if far else 17
            fat = long * .285 * (1 - .24 * np.cos(a)) * (1 + .05 * np.sin(a * 3 + e[4]))      # heavier below
            r1 = norm(np.cross(down, face + right * (1.6 * e[4])))          # the seam may look any way
            r2 = np.cross(down, r1)
            turn = np.arange(K) / (K - 1) * 2 * math.pi
            ring = np.sin(a) ** .90 * fat
            lump = 1 - .085 * np.abs(np.cos(turn))[None] ** 14 * np.sin(a)[:, None] + .030 * np.sin(turn * 5 + e[4])[None] * np.sin(a)[:, None] + dry * .12 * np.sin(turn * 4 + a[:, None] * 5)
            V = hang + ((1 - np.cos(a)) / 2 * long)[:, None, None] * down + (ring[:, None] * lump)[..., None] * (np.cos(turn)[None, :, None] * r1 + np.sin(turn)[None, :, None] * r2)
            green = np.clip((.62 - ripe) / .3, 0, 1)
            tint = (np.ones(3) * (.86 + .14 * k[2])) * (1 - green) + np.array((.46, .74, .75)) * green
            N = V - (V[:, :-1].mean(1, keepdims=True))
            patch(w, V, N + 1e-9 + np.cos(a)[:, None, None] * -down * .01, place(5 if dry else 2, turn[None] / (2 * math.pi), (a / math.pi)[:, None]), tint, np.array((.1 * z / H, .35, k[3], 0)), .15)
    return w


if __name__ == "__main__":
    paint()
    write("moorvine", ["moorvine_net", "moorvine_post", "moorvine_young"], kinds.STATES, grow, step=(1.9, .8))
