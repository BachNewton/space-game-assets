"""Undertone's landmark, built by tools/capital_city.py. Metres, ground at z = 0."""
import math

import numpy as np


def the_kept_door(api, lm):
    """Two black folded masses that almost meet. The gap between them never closes, and only light comes out of it."""
    r, h = lm["r"], lm["h"]
    base = api.Geo(1)
    nine = lambda s, z, t=0.: [(s * r * k * math.cos(math.radians(a + t)), s * r * k * math.sin(math.radians(a + t)), z) for a, k in ((0, 1), (38, .92), (81, 1.0), (118, .88), (160, .97), (203, .9), (246, 1.0), (285, .9), (324, .98))]
    base.loft([nine(1.0, 0), nine(1.0, 7), nine(.96, 9)], "dark", "stone_c")
    base.loft([nine(.78, 9), nine(.76, 20)], "stone_b", "dark")
    api.add("court", base)
    shell = api.material("folded stone", (.050, .034, .066), .3, .38)
    plum = api.material("folded plum", (.115, .050, .105), .3, .40)
    ring = lambda pts, z: [(x * r, y * r, z) for x, y in pts]
    # plan of each half, anticlockwise; the inner edge runs along the gap
    west = ([(-.62, -.30), (-.10, -.60), (-.035, -.10), (-.035, .28), (-.22, .52), (-.58, .26)], [(-.50, -.22), (-.09, -.44), (-.035, -.08), (-.035, .24), (-.20, .40), (-.44, .20)],
            [(-.24, -.10), (-.07, -.20), (-.035, -.06), (-.035, .14), (-.12, .19), (-.22, .10)], [(-.075, -.02), (-.05, -.05), (-.036, -.03), (-.036, .04), (-.05, .06), (-.07, .03)])
    east = ([(.035, -.16), (.18, -.46), (.60, -.20), (.66, .22), (.16, .62), (.035, .22)], [(.035, -.13), (.16, -.34), (.48, -.14), (.50, .18), (.14, .46), (.035, .18)],
            [(.035, -.09), (.10, -.18), (.26, -.08), (.27, .10), (.10, .24), (.035, .12)], [(.036, -.04), (.05, -.05), (.075, -.02), (.078, .03), (.05, .06), (.036, .04)])
    for name, plan, levels, mat in (("west", west, (9, .20, .62, 1.0), shell), ("east", east, (9, .30, .55, .80), plum)):
        g = api.Geo(2)
        z = [levels[0]] + [v * h for v in levels[1:]]
        g.loft([ring(p, a) for p, a in zip(plan, z)], "dark", "dark")
        api.add(f"half_{name}", g, material=mat)
        lines = api.Geo(3)                                  # thin silver lines along the folds
        for i in range(6):
            pts = [np.array(ring(p, a)[i]) * (1.006, 1.006, 1) for p, a in zip(plan, z)]
            for a, b in zip(pts, pts[1:]):
                d = np.array([-(b - a)[1] - a[1] * .02, (b - a)[0] + a[0] * .02, 0])
                d = d / max(np.linalg.norm(d), 1e-6) * 2.2
                lines.face([a - d, a + d, b + d, b - d], "metal")
                lines.face([b - d, b + d, a + d, a - d], "metal")
        api.add(f"folds_{name}", lines)
    light = api.Geo(4)                                      # the light in the gap, set back so it only shows from ahead
    for x, s in ((-.012, 1), (.012, -1)):
        q = [(x * r, -.06 * r, 12), (x * r, .16 * r, 12), (x * r, .06 * r, h * .78), (x * r, -.02 * r, h * .78)]
        light.face(q[::s], "glow")
        light.face(q[::-s], "glow")
    light.face([(-.03 * r, -.70 * r, 10.5), (.03 * r, -.70 * r, 10.5), (.03 * r, .70 * r, 10.5), (-.03 * r, .70 * r, 10.5)], "glow")
    api.add("gap_light", light)
    ward = api.Geo(5)                                       # standing blades round the court, every one turned away
    for i in range(28):
        a = math.tau * i / 28
        if abs(math.sin(a)) > .97:
            continue
        c, s = math.cos(a), math.sin(a)
        t = a + .5
        u, v = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
        p = np.array([c, s]) * r * .87
        hh = 60 + 34 * math.sin(i * 2.4)
        q = lambda k, z: [(*(p + v * k * 13 + u * 2.4), z), (*(p + v * k * -13 + u * 2.4), z), (*(p - v * k * 13 - u * 2.4), z), (*(p + v * k * 13 - u * 2.4), z)]
        ward.loft([q(1, 9), q(.9, hh * .6), q(.25, hh)], "stone_b", "metal")
    api.add("ward", ward)
