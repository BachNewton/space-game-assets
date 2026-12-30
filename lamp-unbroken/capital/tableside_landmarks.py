"""Tableside's landmarks, built by tools/capital_city.py. Metres, ground at z = 0."""
import math

import numpy as np


def the_long_table(api, lm):
    """A hall as long as the river front, open at both sides, under seven curved bands, each from another quarter."""
    r, h = lm["r"], lm["h"]
    L = r * .93
    g = api.Geo(1)
    g.box(2 * L + 60, 230, 6, wall="stone_a", cap="paved")
    g.box(2 * L, 170, 6, z=6, wall="stone_c", cap="pale")
    g.box(2 * L * .92, 26, 5, z=12, wall="bronze", cap="glow")               # the table itself, one line of light
    for s in (-1, 1):
        g.box(2 * L * .90, 9, 3, 0, s * 34, 12, wall="stone_a", cap="roof_a")
    for k in range(9):                                                      # steps down to the river
        g.box(2 * L * (1 - .05 * k), 14, 6 - .6 * k, 0, -122 - 14 * k, 0, wall="stone_a", cap="paved" if k % 2 else "stone_a")
    api.add("hall", g)
    tones = ("roof_b", "roof_a", "pale", "roof_c", "roof_b", "roof_a", "pale")
    for i in range(7):
        x = -L * .84 + i * L * .28
        band, seam = api.Geo(2 + i), api.Geo(20 + i)
        rows, line = [], []
        high = h * (.80 + .20 * math.sin(math.pi * (i + .5) / 7))
        for t in np.linspace(0, 1, 21):
            a = math.pi * t
            y, z = -108 * math.cos(a), 4 + high * math.sin(a) ** .8
            half = 23 + 15 * math.sin(a)
            lean = 34 * (t - .5) + x
            up = np.array([0, -math.cos(a), math.sin(a)]) * 3.2
            p = np.array([lean, y, z])
            e = np.array([1.0, 0, 0])
            rows.append([p - e * half - up, p + e * half - up, p + e * half + up, p - e * half + up])
            line.append(p + up * 1.5)
        band.loft(rows, tones[i], None, True)
        seam.beam(line, 5, 2.5, "bronze", "bronze" if i != 3 else "glow")
        api.add(f"band_{i + 1}", band)
        api.add(f"band_seam_{i + 1}", seam)


def the_mended_bridge(api, lm):
    """Two old arches of grey stone and a golden span between them, standing a little proud of the old deck.
    The landmark's own position is the south bridgehead; the crossing runs 600 m along +X from it."""
    r, h = 300, lm["h"]
    g, gold = api.Geo(1), api.Geo(2)
    deck = lambda x: 3 + 33 * math.cos(math.pi * x / (2 * r))
    xs = np.linspace(-r, r, 29)
    old = [(x, 0, deck(x)) for x in xs]
    g.beam([p for p in old if p[0] <= -r * .20], 34, 7, "stone_c", "paved")
    g.beam([p for p in old if p[0] >= r * .20], 34, 7, "stone_c", "paved")
    for s in (-1, 1):
        for x in (r * .30, r * .72):
            g.box(26, 44, deck(x) - 6, s * x, 0, 0, wall="stone_a", cap="stone_a", top=.8)
        for y in (-19, 19):
            g.beam([(s * (r * .30 + (r * .42) * t), y, 6 + 24 * math.sin(math.pi * t)) for t in np.linspace(0, 1, 11)], 5, 5, "stone_c", "stone_c")
        g.beam([(s * r * .24, s * 9, deck(r * .24)), (s * r * .16, s * 13, deck(0) - 9)], 7, 4, "stone_c", "stone_c")        # the broken end, left as it was
    gold.beam([(x, 0, deck(x) + 5) for x in np.linspace(-r * .27, r * .27, 11)], 40, 6, "bronze", "bronze")
    for y in (-20, 20):
        gold.beam([(r * .30 * t, y * (1 - .35 * (1 - t * t)), deck(0) + 3 + (h - 38) * (1 - t * t)) for t in np.linspace(-1, 1, 21)], 6, 6, "bronze", "bronze")
        for t in np.linspace(-.8, .8, 9):
            gold.beam([(r * .30 * t, y, deck(0) + 4), (r * .30 * t + .01, y * (1 - .35 * (1 - t * t)), deck(0) + 3 + (h - 38) * (1 - t * t))], 1.6, 1.6, "bronze", "bronze")
    gold.beam([(x, 0, deck(x) + 5.6) for x in np.linspace(-r * .27, r * .27, 9)], 3, .8, "glow", "glow")
    api.add("old_arches", g, at=(r, 0, 0))
    api.add("golden_span", gold, at=(r, 0, 0))


def the_unlit_garden(api, lm):
    """A ring of plain standing stones, one for each street that was lost, round still water. No light anywhere."""
    r, h = lm["r"], lm["h"]
    g = api.Geo(1)
    g.lathe([(r * 1.14, 0), (r * 1.14, 3), (r * 1.11, 4)], 40, wall="stone_a", cap="green")
    g.lathe([(r * .42, 4), (r * .42, 6), (r * .39, 6)], 32, wall="stone_c", cap="dark")
    for k in range(27):
        a = 2 * math.pi * k / 27
        if k == 6:
            continue                                                        # a gap where people walk in
        g.box(9, 4.5, h * (.55 + .45 * math.sin(k * 2.4) ** 2), math.cos(a) * r * .72, math.sin(a) * r * .72, 4, a + math.pi / 2, wall="stone_c", cap="stone_c", top=.8)
    api.add("stones", g)
