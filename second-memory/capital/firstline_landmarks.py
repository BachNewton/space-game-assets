"""The landmark of Firstline, built by tools/capital_city.py."""
import math


def the_unbroken_page(api, lm):
    """A lit core held by two rising ribbons, broad and old at the foot, narrow and new at the top."""
    g = api.Geo(28)
    core, height, steps, turns = 46, 600, 132, 2.6
    g.lathe([(330, 0), (330, 14), (300, 26), (120, 40), (74, 70)], 48, wall="stone_a", cap="stone_a")
    g.lathe([(core, 40), (core * .92, 300), (core * .70, 520), (core * .40, 596), (4, 640)], 32, wall="stone_b", cap="accent")
    lit = api.Geo(29)
    for k in range(9):
        z = 88 + k * 52
        lit.lathe([(core + 1, z), (core + 6, z + 5), (core + 6, z + 15), (core + 1, z + 20)], 32, wall="glow", cap=None)
    api.add("core light", lit)
    for start in (0, math.pi):
        prev = None
        for k in range(steps + 1):
            u = k / steps
            a, z = start + 2 * math.pi * turns * u, 30 + (height - 60) * u
            r, deep, tall = 215 - 135 * u, 60 - 30 * u, 44 - 20 * u
            c, s = math.cos(a), math.sin(a)
            ring = [((r + d) * c, (r + d) * s, z + h) for d, h in ((-deep / 2, 0), (deep / 2, 0), (deep / 2, tall), (deep / 2 - 8, tall + 7), (-deep / 2, tall))]
            if prev:
                for j in range(5):
                    skin = ("bronze", "wall_a", "accent", "green", "wall_b")[j]
                    v = (z % 200) / 256
                    uv = [(u * 40 % .9, v), (u * 40 % .9 + .09, v), (u * 40 % .9 + .09, v + tall / 256), (u * 40 % .9, v + tall / 256)] if skin.startswith("wall") else None
                    face = [prev[j], ring[j], ring[(j + 1) % 5], prev[(j + 1) % 5]]
                    g.face(face[::-1] if j == 4 and uv is None else face, skin, uv)
            else:
                g.face(ring, "stone_a")
            prev = ring
            if k % 11 == 5:
                g.beam([(core * .6 * c, core * .6 * s, z + tall / 2), ((r - deep / 2 + 4) * c, (r - deep / 2 + 4) * s, z + tall / 2)], 12, 10, "accent", "accent")
        g.face(prev[::-1], "stone_a")
    api.add("ribbons", g)
