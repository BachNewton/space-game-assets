"""The Remaking's landmark, built by tools/capital_city.py: a second loop like Unanimous, growing out of the ground. Metres, ground at z = 0."""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import hull

LIFT, GAP = 470.0, (0.35, 1.75)                       # how high its middle stands, and the stretch of the loop still open


def the_next_yes(api, lm):
    pearl = api.material("new porcelain", (.74, .725, .715), .22, .34)
    span = np.linspace(GAP[1], GAP[0] + 2 * math.pi, 150)
    q = np.array([-1, -.95, -.8, -.5, -.1, .1, .5, .8, .95, 1])
    shift = np.array([0, 0, LIFT])
    side = lambda u: hull.surface(np.full(len(q), u), q * hull.half_width(u))
    rows = [np.vstack([side(u)[:-1], side(u + 2 * math.pi)[:-1]]) + shift for u in span]
    skin, black, light = api.Geo(1), api.Geo(2), api.Geo(3)
    n = len(rows[0])
    for a, b in zip(rows[:-1], rows[1:]):
        for k in range(n):
            j = (k + 1) % n
            pts = [a[j], a[k], b[k], b[j]]
            if max(p[2] for p in pts) > -20:
                (black if k in (4, 13) else skin).face(pts, "dark" if k in (4, 13) else "pale", None, True)
    api.add("skin", skin, material=pearl)
    api.add("seam", black)
    ribs = api.Geo(4)
    for u in np.linspace(GAP[0] + .03, GAP[1] - .03, 17):        # bare frames and stringers where the skin hasn't closed yet
        ring = np.vstack([side(u)[:-1], side(u + 2 * math.pi)[:-1]]) + shift
        ring = np.vstack([ring, ring[:1]])
        ribs.beam(ring, 9, 9, "metal", "stone_a")
    for k in range(0, n, 3):
        ribs.beam(np.array([(np.vstack([side(u)[:-1], side(u + 2 * math.pi)[:-1]]) + shift)[k] for u in np.linspace(*GAP, 26)]), 7, 7, "metal", "stone_b")
    for u in np.linspace(GAP[1], GAP[0] + 2 * math.pi, 120):     # rose light down the channel, both ways round
        for U in (u, u + 2 * math.pi):
            a, b = (hull.surface(np.array([-3., 3.]) * 0 + x, np.array([-7., 7.]), 2.5) + shift for x in (U, U + .035))
            if a[0][2] > 5:
                light.face([a[1], a[0], b[0], b[1]], "glow")
    api.add("seam light", light)
    foot = api.Geo(5)                                            # the ground itself draws up around its feet
    low = np.array([p for r in rows for p in r if -60 < p[2] < 40])
    c = low[:, :2].mean(0)
    for r, z in ((640, 26), (560, 44), (470, 58)):
        foot.lathe([(r, 0), (r - 8, z), (r - 46, z + 3)], 72, c[0], c[1], 1.0, "stone_a", "paved")
    for k in range(12):                                          # feeder halls, one at the end of each spoke
        t = 2 * math.pi * k / 12 + .2
        x, y = c[0] + 760 * math.cos(t), c[1] + 760 * math.sin(t)
        foot.box(300, 74, 46, x, y, 0, t, "stone_c", "stone_a", .8)
        foot.box(300, 10, 5, x, y, 46, t, "glow", "glow", .9)
    api.add("feet", foot)
    cranes = api.Geo(6)
    for u in (GAP[0] + .1, GAP[1] - .1, (GAP[0] + GAP[1]) / 2):  # growing arms that lay the next frame
        p = hull.surface(u, 0) + shift
        for s in (-1, 1):
            base = np.array([p[0] + s * 150, p[1] - 260 * s, 0.])
            line = [base + (np.array([p[0] + s * 40, p[1] - 90 * s, p[2] + 60]) - base) * k + np.array([0, 0, 180 * math.sin(math.pi * k)]) * (1 - k) for k in np.linspace(0, 1, 12)]
            cranes.beam(line, 16, 16, "stone_c", "stone_a")
    api.add("arms", cranes)
