"""Custom landmark for Twelve Fires: twelve open furnaces around the oath ground."""
import math


def the_twelve_fires(api, lm):
    g = api.Geo(12)
    g.lathe([(600, 0), (600, 14), (585, 18), (420, 18), (410, 6)], 48, wall="stone_a", cap="paved", soft=False)    # raised ring terrace, sunken oath ground
    for k in range(12):
        a = 2 * math.pi * (k + .5) / 12
        x, y = 500 * math.cos(a), 500 * math.sin(a)
        tall = 330 if k % 3 == 1 else 270                                                                       # broad fluted stacks, banded with heat
        prof, z, r = [(74, 14), (70, 60)], 60, 58
        g.lathe(prof, 12, x, y, wall="stone_b", cap="stone_b", soft=False)
        while z < tall - 40:
            g.lathe([(r - 9, z), (r - 9, z + 7)], 12, x, y, wall="glow", cap="dark", soft=False)
            g.lathe([(r, z + 7), (r - 2.5, z + 36)], 12, x, y, wall="stone_b" if k % 2 else "stone_c", cap="dark", soft=False)
            z, r = z + 36, r - 2.5
        g.lathe([(r + 5, z), (r + 9, z + 24)], 12, x, y, wall="accent", cap="glow", soft=False)
        b = 2 * math.pi * k / 12                                                                                # low walls between the fires, open to the avenues
        g.box(34, 190, 46, 505 * math.cos(b), 505 * math.sin(b), 14, b, "stone_a", "roof_a", .8)
    g.lathe([(120, 0), (112, 16), (70, 20), (66, 44), (52, 46)], 24, wall="stone_c", cap="glow", soft=False)        # the first hearth, in the middle
    for k in range(4):
        a = math.pi / 2 * k + math.pi / 4
        g.box(26, 26, 96, 92 * math.cos(a), 92 * math.sin(a), 6, a, "metal", "accent", .7)
    api.add("The Twelve Fires", g)
