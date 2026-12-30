"""Commonhold's landmark, built by tools/capital_city.py. Metres, ground at z = 0."""
import math

import numpy as np


def the_open_hand(api, lm):
    """Five leaning spires, like an open hand, around a bowl where anyone may speak."""
    r, h = lm["r"], lm["h"]
    g = api.Geo(1)
    # stepped bowl, pool and speaking floor
    g.lathe([(r * .98, 0), (r * .98, 9), (r * .92, 11)], 48, wall="stone_a", cap="paved")
    g.lathe([(r * .47, 11), (r * .50, 58), (r * .45, 60)], 48, wall="glass", cap=None)
    for k in range(5):
        g.loft([api.ring(r * (.45 - .06 * k), 48, 60 - 9 * k), api.ring(r * (.39 - .06 * k), 48, 60 - 9 * k)], "stone_a", None)
        g.loft([api.ring(r * (.39 - .06 * k), 48, 60 - 9 * k), api.ring(r * (.39 - .06 * k), 48, 51 - 9 * k)], "lamp" if k % 2 else "stone_c", None)
    g.face(api.ring(r * .15, 24, 15), "glow")
    g.lathe([(r * .05, 15), (r * .04, 24)], 16, wall="bronze", cap="pale")
    # bronze ring that ties the spires together
    ring = [[((r * .60 + 9 * math.cos(b)) * math.cos(a), (r * .60 + 9 * math.cos(b)) * math.sin(a), h * .30 + 9 * math.sin(b)) for b in np.arange(6) * math.pi / 3] for a in np.linspace(0, 2 * math.pi, 61)]
    g.loft(ring[::-1], "bronze", None, True)
    api.add("bowl", g)

    pearl = api.material("pearl", (.74, .75, .77), .35, .28)
    for i, (turn, size) in enumerate(((0, .80), (72, 1.0), (144, .96), (216, .90), (288, .70))):
        shell, light = api.Geo(2), api.Geo(3)
        rows, strip = [], []
        for t in np.linspace(0, 1, 15):
            out = r * (.66 - .20 * math.sin(math.pi * min(t * 1.25, 1)) + .52 * t ** 2.6)
            z = h * size * (t ** .93)
            wide = r * .235 * (math.sin(math.pi * (.20 + .80 * t)) ** .8 + .015)
            thick = r * .075 * (1 - t) ** .7 + 1.5
            rows.append([(out + thick * .3, -wide, z), (out + thick, -wide * .45, z), (out + thick * 1.15, 0, z), (out + thick, wide * .45, z), (out + thick * .3, wide, z), (out - thick * .55, wide * .4, z), (out - thick * .55, -wide * .4, z)])
            strip.append([(out - thick * .55 - 1.5, wide * .16, z), (out - thick * .55 - 1.5, -wide * .16, z)])
        shell.loft(rows, "pale", None, True)
        for a, b in zip(strip[:-1], strip[1:]):
            light.face([a[0], a[1], b[1], b[0]][::-1], "glow")
            light.face([a[0], a[1], b[1], b[0]], "glow")
        light.lathe([(r * .15, 9), (r * .13, 26)], 12, r * .70, 0, wall="bronze", cap="stone_a")
        turn = math.radians(turn)
        api.add(f"spire_{i + 1}", shell, angle=turn, material=pearl)
        api.add(f"spire_light_{i + 1}", light, angle=turn)
