"""The bloom that closes when somebody comes near.  python duskscroll.py

Its world turns one side to a red sun that never moves. Light always comes low from the same direction, so its leaves stand side by side in one plane, nearly black, and its bloom is one long blade wound into a scroll, high at the back and low toward the light.
Whatever grazes there is warm. Fine hairs on the rim feel warmth, and the scroll winds itself shut. So an open bloom says that nobody is near, and a shut one in an empty room says that somebody is.
"""
import math

import numpy as np

import kinds
from mesh import Wood, norm
from paint import fbm, mix, step
from worlds import Sheet, fold, patch, pipe, place, write

K = kinds.KINDS["duskscroll"]
STATES = ("fresh", "shut", "thirsty", "dead")
TURNS = 3.4


def paint():
    s = Sheet("duskscroll")
    u, v = s.u, s.v
    big, mid, fine = fbm(u, v, 3, 3, 4, 3201), fbm(u, v, 11, 11, 4, 3202), fbm(u, v, 70, 30, 3, 3203)
    for cell, dry in ((0, 0), (4, 1)):                                 # outside: leathery, with ribs that run up
        rib = np.abs(fbm(u + .04 * big * v, v * .2, 26, 2, 2, 3204))
        C = mix(np.broadcast_to(np.float32((.030, .019, .030) if not dry else (.085, .060, .046)), (*u.shape, 3)), (.085, .050, .078) if not dry else (.15, .11, .08), .6 * step(.14, .0, rib) + .35 * step(.55, 1., v))
        s.put(cell, C * (1 + .30 * mid + .18 * fine)[..., None], .00022 * step(.16, 0, rib) + .00006 * fine, .46 + .10 * mid + .25 * dry, .05)
    for cell, dry in ((1, 0), (5, 1)):                                 # inside: ash and dusk, darker where it goes down
        rib = np.abs(fbm(u + .05 * big * v, v * .16, 30, 2, 3, 3210))
        C = mix(np.broadcast_to(np.float32((.045, .020, .034) if not dry else (.10, .068, .05)), (*u.shape, 3)), (.128, .098, .132) if not dry else (.24, .175, .125), step(.10, .80, v + .10 * mid))
        C = mix(C, (.018, .040, .043) if not dry else (.08, .055, .04), .60 * step(.10, .0, rib) * step(1.0, .25, v))
        C = mix(C, (.270, .215, .225) if not dry else (.2, .14, .1), .7 * step(.90, 1., v + .02 * mid))
        s.put(cell, C * (1 + .14 * big + .10 * fine)[..., None], .00010 * step(.14, 0, rib) + .00003 * fine, .55 + .08 * mid + .2 * dry, .05)
    rng, A, C = np.random.default_rng(5), np.zeros_like(u), np.broadcast_to(np.float32((.24, .19, .20)), (*u.shape, 3)).copy()
    for i in range(44):                                                # the hairs of the rim
        b, high, lean = (i + rng.uniform(.2, .8)) / 44, rng.uniform(.5, .97), rng.normal(0, .035)
        t = np.clip(v / high, 0, 1)
        A = np.maximum(A, (np.abs(u - b - lean * t ** 2) < .0042 * (1 - .55 * t)) & (v < high) | (np.hypot(u - b - lean, (v - high)) < .0044))
    s.put(2, C * (.6 + .6 * v)[..., None], 0 * u, .5, .04, A)
    line = fbm(u, v, 26, 4, 3, 3220)
    s.put(3, mix(np.broadcast_to(np.float32((.050, .030, .042)), (*u.shape, 3)), (.13, .085, .075), .5 * step(.2, .7, mid)) * (1 + .3 * line)[..., None], .0003 * line, .55, .03)
    s.put(7, np.float32((.13, .09, .065)) * (1 + .4 * line)[..., None], .0005 * line, .85, .03)
    vein = np.abs(fbm(u, v * .3, 40, 2, 2, 3230))                      # a leaf: thick, black, with a bloom of wax
    s.put(6, mix(np.float32((.016, .013, .018)) * (1 + .4 * mid)[..., None], (.085, .078, .092), .45 * step(.1, .8, big + .5 * mid) + .3 * step(.08, 0, vein)), .00012 * step(.12, 0, vein), .38 + .2 * step(.1, .8, big + .5 * mid), .03)
    s.save()


def scroll(w, base, axis, state, far, size=1.):
    """One blade wound round the axis. Its length from foot to rim is the same open and shut."""
    opened = {"fresh": 1., "shut": 0., "thirsty": .62, "dead": .22}[state]
    dry, slack = state == "dead", {"thirsty": .5, "dead": 1.}.get(state, 0.)
    M, rows = (60, [0, 20, 40, 60]) if far else (190, [0, 6, 13, 20, 27, 34, 41, 47, 52, 56, 60])
    s, T = np.linspace(0, 1, M), np.linspace(0, 1, 61)
    an = math.pi * 2 * TURNS * s - 2 * math.pi * TURNS + math.pi * .62       # its outer edge ends at one side, toward the viewer
    side = norm(np.cross((0, 1, 0), axis))                             # right
    back = np.cross(axis, side)                                        # away from the light
    R = np.cos(an)[:, None] * side + np.sin(an)[:, None] * back        # outward
    toward = -np.sin(an)                                               # 1 on the side of the light
    L = size * (.052 + .066 * s ** 1.1) * (1 - .20 * toward) * (1 - .55 * s ** 26) * (1 - .35 * (1 - s) ** 9)
    L = L * (1 + .030 * np.sin(an * 3.1) + .02 * np.sin(an * 7.3 + 1))
    flare = (.10 + 1.38 * s ** 1.25) * (1 + .16 * toward)
    wave = .22 * s * np.sin(an * 5 + 1.3) + .13 * s * np.sin(an * 11.3)
    way_open = .10 + .18 * s[:, None] + flare[:, None] * T ** 1.5 + wave[:, None] * T ** 4 + .5 * s[:, None] * np.clip((T - .8) / .2, 0, 1) ** 2
    way_shut = (.34 + .10 * s[:, None]) - (1.02 + .1 * s[:, None]) * T + .05 * wave[:, None] * T ** 3
    way = way_shut + (way_open - way_shut) * opened + slack * .35 * np.sin(an * 4.3)[:, None] * T ** 2
    cum = lambda f: np.c_[np.zeros(M), np.cumsum((f[:, 1:] + f[:, :-1]) / 2, 1)] / 60     # noqa: E731
    tight = .0016 + .0056 * s[:, None]
    r = .0035 + (.0085 + .0110 * opened) * s[:, None] + cum(np.sin(way)) * L[:, None]
    r = tight + .5 * ((r - tight) + np.sqrt((r - tight) ** 2 + .0012 ** 2))   # turns never go through each other
    V = base + r[..., None] * R[:, None] + (cum(np.cos(way)) * L[:, None])[..., None] * axis
    V = V - np.array((0, 0, .030)) * (slack * T ** 2 * s[:, None])[..., None]
    inner = -np.cos(way)[..., None] * R[:, None] + np.sin(way)[..., None] * axis
    V, inner, t = V[:, rows], inner[:, rows], T[rows]
    U = lambda c: place(c, fold(s[:, None] * TURNS * 2.6 + .0 * t), t[None])     # noqa: E731
    deep = (.45 + .55 * np.clip(t * 1.5 * (.4 + .6 * s[:, None]) + .15, 0, 1))[..., None] * np.ones(3)
    wind = np.array((.5, .25, .3, 0))
    N = patch(w, V, inner, U(5 if dry else 1), deep, wind, .5 * t[None] ** 2)
    thick = .0010 * size * np.minimum(1, (1 - t) * 8) * np.minimum(1, np.minimum(s, 1 - s)[:, None] * 30)
    patch(w, V - N * thick[..., None], -inner, U(4 if dry else 0), np.ones(3), wind, .5 * t[None] ** 2)
    if not far:                                                        # hairs along the rim
        d = norm(V[:, -1] - V[:, -2])
        H = np.stack([V[:, -1] - d * .0008, V[:, -1] + d * .0115 * (1 - .4 * slack)], 0)
        x = np.r_[0, np.cumsum(np.linalg.norm(np.diff(V[:, -1], axis=0), axis=1))] / .05
        patch(w, H, N[:, -1], place(2, .07 + .86 * fold(x)[None], np.array([.05, .93])[:, None]), np.ones(3) * (1 if not dry else .5), wind, np.array([.5, 1])[:, None])


def grow(name, state, far):
    w, q = Wood(), kinds.SHAPES[name]
    dry, slack = state == "dead", {"thirsty": .45, "dead": 1.}.get(state, 0.)
    z = np.linspace(0, 1, 6 if far else 14)
    high = q["high"]
    x = .012 * np.sin(z * 3.0)
    y = .012 - .050 * z ** 2.2 - .055 * slack * z ** 3                 # it leans to the light
    P = np.stack([x, y, high * z * (1 - .10 * slack)], 1)
    R = .0062 - .0016 * z + .0030 * np.exp(-z * 14) + .0022 * np.exp(-((1 - z) / .06) ** 2)
    W = np.c_[.5 * z ** 2, 0 * z, 0 * z + .3, 0 * z]
    pipe(w, P, R * (1 - .25 * dry), 7 if dry else 3, np.ones(3), W, 5 if far else 10)
    a = .62 + (.95 if dry else 1.15) * slack
    scroll(w, P[-1] - .004 * norm(P[-1] - P[-2]), np.array((0, -math.sin(a), math.cos(a))), state, far, .72 if dry else 1.)
    for i, (x0, long, lean, turn) in enumerate(q["leaves"]):           # leaves stand in one plane, and none shades another
        n, t = (3, np.linspace(0, 1, 5)) if far else (7, np.sin(np.linspace(0, 1, 17) * math.pi / 2))
        e = np.linspace(-1, 1, n)
        wide = .0185 * np.sqrt(np.clip(1 - ((t - .62) / (.62 if 1 else 1)) ** 2, 0, 1)) * (1 - t ** 9) + .0028 * (1 - t)
        mid = np.stack([x0 * (.25 + .75 * t ** .7) + lean * long * t ** 1.6, .016 + .004 * i + .010 * t ** 2 - slack * .06 * t ** 2.5, long * (t - .12 * lean ** 2 * t) * (1 - .22 * slack * t ** 2)], 1)
        mid[:, 2] += .004
        c = norm(np.gradient(mid, axis=0))
        o = norm(np.cross(c, (math.sin(turn), -math.cos(turn), 0)))
        face = np.cross(o, c)
        face = face * np.sign(-face[:, 1:2] + 1e-9)
        cup = (.22 + .8 * slack) * wide[:, None] * e ** 2
        V = mid[:, None] + o[:, None] * (wide[:, None] * e * (1 - .35 * slack))[..., None] + face[:, None] * cup[..., None]
        U = place(4 if dry else 6, (e + 1) / 2, t[:, None])
        wind = np.array((.3, .1, .2 + .2 * i, 0))
        N = patch(w, V, face[:, None], U, np.ones(3), wind, .3 * t[:, None])
        fat = .0011 * np.sin(math.pi * np.clip(t, .02, .98))[:, None] * (1 - e ** 2)
        patch(w, V - N * fat[..., None], -face[:, None], U, np.ones(3) * .8, wind, .3 * t[:, None])
    return w


if __name__ == "__main__":
    paint()
    write("duskscroll", [n for n, q in kinds.SHAPES.items() if q["kind"] == "duskscroll"], STATES, grow, step=(.5, .5))
