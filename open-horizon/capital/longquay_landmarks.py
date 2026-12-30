"""Longquay's landmark, built by tools/capital_city.py. Metres, ground at z = 0."""
import math

import numpy as np


def the_common_quays(api, lm):
    """Three swept quays, like the hulls of a trimaran, joined round the First Lamp: open to any ship."""
    r, h = 1250, lm["h"]                                            # the quays reach far past their island
    base = api.Geo(5)
    base.lathe([(250, -6), (250, 10), (236, 14)], 48, wall="stone_a", cap="paved")
    base.lathe([(170, 14), (178, 34), (168, 52), (110, 70), (60, 76)], 40, wall="pale", cap="bronze")       # market hall under one roof
    for k in range(20):                                              # ribs of the hall roof
        a = 2 * math.pi * k / 20
        base.beam([(q * math.cos(a), q * math.sin(a), z) for q, z in ((186, 14), (184, 36), (172, 55), (112, 73), (62, 79))], 7, 6, "bronze", "bronze")
    base.lathe([(181, 20), (181, 27)], 40, wall="lamp", cap=None)
    base.lathe([(34, 76), (22, 100), (15, 140), (14, h - 34), (24, h - 28), (24, h - 20)], 24, wall="pale", cap="stone_a")
    base.lathe([(12, h - 20), (15, h - 10), (12, h)], 20, wall="glow", cap="bronze")
    base.lathe([(21, h), (14, h + 7), (2, h + 20)], 20, wall="bronze", cap=None)
    api.add("first_lamp", base)
    for i, (turn, reach) in enumerate(((-90, 1.0), (-28, .84), (-152, .84))):
        g = api.Geo(20 + i)
        t = np.linspace(0, 1, 25)
        out = 215 + (r - 215) * reach * t
        side = (0 if i == 0 else (1 if i == 1 else -1)) * -210 * t ** 2                                       # outer quays sweep in, sheltering the middle
        line = np.stack([out, side, np.full_like(t, 13)], 1)
        wide = 44 * (1 - .45 * t)
        for a, b, wa, wb in zip(line[:-1], line[1:], wide[:-1], wide[1:]):
            g.beam([a, b], (wa + wb) / 2, 22, "stone_a", "paved")
            lift = np.array([0, 0, .6])
            g.beam([a + lift, b + lift], 5, 1, "lamp", "glow")
        for k in range(2, 23, 3):                                    # sheds down the middle, ships' berths either side
            c, d = line[k], line[k + 1]
            ang = math.atan2(d[1] - c[1], d[0] - c[0])
            g.box(46, wide[k] * .48, 15, c[0], c[1], 13, ang, wall="wall_b", cap="bronze", top=.86)
            if k % 2 == 0:
                n = np.array([-math.sin(ang), math.cos(ang)])
                for s in (-1, 1):
                    p = c[:2] + n * s * (wide[k] / 2 + 24)
                    f = np.array([math.cos(ang), math.sin(ang)])
                    rows = []
                    for u, w, z0, z1 in ((-46, 1, 7, 9), (-26, 8, 3, 14), (0, 11, 2, 18), (28, 9, 3, 15), (36, 6, 5, 12)):
                        q = p + f * u
                        rows.append([(*(q + n * w), z0 + 4), (*(q + n * w * .5), z1), (*(q - n * w * .5), z1), (*(q - n * w), z0 + 4), (*(q - n * w * .5), z0), (*(q + n * w * .5), z0)])
                    g.loft(rows, "pale", "bronze", False, True)
        e = line[-1]
        g.lathe([(30, -4), (30, 15), (10, 18), (7, 52), (10, 54)], 16, e[0], e[1], wall="stone_a", cap="bronze")   # end lights
        g.lathe([(6, 54), (7, 60), (5, 66)], 12, e[0], e[1], wall="glow", cap="bronze")
        api.add(f"quay_{i + 1}", g, angle=math.radians(turn))
