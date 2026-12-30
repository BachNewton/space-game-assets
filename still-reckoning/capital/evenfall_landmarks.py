"""Landmark of Evenfall: two upright slabs of unequal height with one slit of light between them.

At noon on the longest day the light falls through the slit onto the Long Walk, and the Order checks its calendar.
"""
import numpy as np


def slab(g, x, thick, length, height, rake):
    """A tall blade: flat faces, narrow curved ends, its leading edge raked toward the top."""
    rings = []
    for k in np.linspace(0, 1, 9):
        a, b = -length / 2 + rake * k ** 1.6, length / 2 - .06 * length * k
        w = thick / 2 * (1 - .12 * k)
        c = thick * .45
        rings.append([(x - w, a + c, height * k), (x - w * .5, a, height * k), (x + w * .5, a, height * k), (x + w, a + c, height * k),
                      (x + w, b - c, height * k), (x + w * .5, b, height * k), (x - w * .5, b, height * k), (x - w, b - c, height * k)])
    g.loft(rings, wall="wall_a", cap="roof_a")


def the_first_measure(api, lm):
    g = api.Geo(5)
    g.box(520, 360, 10, wall="wall_a", cap="paved")
    g.box(420, 280, 8, z=10, wall="wall_a", cap="paved")
    slab(g, -46, 58, 210, 640, 70)
    slab(g, 46, 58, 180, 500, 55)
    for s in (-1, 1):                      # low colonnades that lead the eye to the slit
        for i in range(9):
            g.box(10, 26, 34, cx=s * 170, cy=-120 + i * 30, z=18, wall="wall_a", cap="roof_a")
    api.add("First Measure", g)
    line = api.Geo(6)
    line.box(5, 120, 470, cy=6, z=18, wall="paved", cap="paved")
    api.add("First Measure Light", line, material=api.material("Slit light", (1.0, .78, .47), 0, .5, (1.0, .78, .47), 2.5, 1))
