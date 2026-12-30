"""Landmarks of Tidefall, drawn for tools/capital_city.py. Metres, ground at z = 0."""
import math

import numpy as np


def hoop(g, R, wide, thick, cz, n, colors, gaps=()):
    """Standing ring in the XZ plane, made of separate armour blocks."""
    for k in range(n):
        if k in gaps:
            continue
        rings = []
        for i in range(3):
            a = 2 * math.pi * (k + .04 + .92 * i / 2) / n
            c, s = math.cos(a), math.sin(a)
            rings.append(np.array([[r * c, y, cz + r * s] for r, y in ((R - thick, -wide), (R, -wide * .8), (R, wide * .8), (R - thick, wide))]))
        g.loft(rings, wall=colors[k % len(colors)], cap=colors[k % len(colors)], bottom=True)


def the_tide_gate(api, lm):
    api.cells = ("stone_a", "stone_b", "stone_c", "accent", "glow", "metal", "dark", "lamp")
    g = api.Geo(3)
    R, cz = 370, 360
    hoop(g, R, 62, 58, cz, 28, ("roof_a", "metal", "roof_a", "roof_c", "metal", "roof_b", "metal"), gaps=(5, 6))
    hoop(g, R - 52, 40, 18, cz, 28, ("dark",))
    hoop(g, R - 66, 12, 10, cz, 84, ("glow", "dark", "dark"))
    for s in (-1, 1):                            # cradles that hold it upright on its island
        for x in (-150, 150):
            g.beam([(x * 1.9, s * 190, 4), (x * 1.25, s * 60, 130)], 34, 34)
        g.box(330, 60, 26, 0, s * 120, 0, wall="stone_b", cap="stone_b")
    for a in (28, 152):                          # homes strapped to its shoulders
        for k in range(5):
            t = math.radians(a + (k - 2) * 7)
            g.box(46, 90, 34, math.cos(t) * (R + 4), 0, cz + math.sin(t) * (R + 4), wall=("wall_b", "wall_c", "wall_a")[k % 3], cap=("roof_b", "roof_c", "roof_a")[k % 3])
    api.add("tide_gate", g)


def first_aground(api, lm):
    g = api.Geo(4)
    rings = []
    for x, w, z0, z1 in ((-330, 18, 60, 120), (-280, 62, 18, 165), (-160, 88, 0, 190), (170, 88, 0, 190), (240, 66, 10, 165), (268, 30, 40, 120)):
        rings.append(np.array([[x, y * w, z] for y, z in ((-.7, z0), (.7, z0), (1, z0 * .6 + z1 * .4), (.72, z1), (-.72, z1), (-1, z0 * .6 + z1 * .4))]))
    g.loft(rings, wall="roof_a", cap="metal", bottom=True)
    for x, m in ((-230, "roof_b"), (-60, "roof_c"), (110, "metal")):
        hoop_rings = []
        for q in (x - 14, x + 14):
            hoop_rings.append(np.array([[q, y * 92, z] for y, z in ((-.72, -2), (.72, -2), (1.02, 76), (.75, 194), (-.75, 194), (-1.02, 76))]))
        g.loft(hoop_rings, wall=m, cap=m, bottom=True)
    for i, (x, y, w, h) in enumerate(((-180, 0, 70, 70), (-95, 10, 60, 120), (-10, -8, 74, 90), (75, 12, 56, 140), (150, -5, 66, 60))):     # the town that grew on its back
        g.box(w, 84, h, x, y, 188, wall=("wall_a", "wall_b", "wall_c")[i % 3], cap=("roof_c", "roof_b", "roof_a")[i % 3], top=.8)
    for s in (-1, 1):
        for x in (-200, -40, 120):
            g.beam([(x, s * 170, 2), (x, s * 82, 120)], 16, 16)
    g.lathe([(20, 188), (18, 320), (3, 330)], n=10, cx=205, wall="metal", cap="glow")
    api.add("first_aground", g)


def the_tally_house(api, lm):
    g = api.Geo(5)
    z = 0
    for i, (r, h, turn, m, c) in enumerate(((190, 60, 0, "wall_c", "roof_a"), (140, 80, 22, "wall_a", "roof_b"), (104, 90, 45, "wall_b", "roof_c"), (74, 90, 67, "wall_a", "roof_a"), (48, 70, 90, "wall_c", "roof_b"))):
        a0 = math.radians(turn)
        rings = [np.array([[q * math.cos(a0 + k * math.pi / 4), q * math.sin(a0 + k * math.pi / 4), zz] for k in range(8)]) for q, zz in ((r, z), (r * .93, z + h))]
        g.loft(rings, wall=m, cap=c)
        z += h
    g.lathe([(14, z), (12, z + 60), (26, z + 66), (26, z + 80), (2, z + 90)], n=10, wall="glow", cap="glow")
    api.add("tally_house", g)
