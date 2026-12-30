"""Landmarks of First Hearth: the Long Lamp and the Common Roof. Called by tools/capital_city.py."""
import math


def hexa(r, z, cx=0.0, cy=0.0, turn=0.0):
    return [(cx + r * math.cos(math.radians(60 * k + turn)), cy + r * math.sin(math.radians(60 * k + turn)), z) for k in range(6)]


def the_long_lamp(api, lm):
    """A six-sided lighthouse 520 m high on three terraces, its lamp room held in a cage of ribs."""
    g, h = api.Geo(1), lm["h"]
    for r, z0, z1 in ((250, 0, 14), (190, 14, 32), (130, 32, 60)):
        g.loft([hexa(r, z0), hexa(r - 6, z1)], "stone_a", "paved")
    g.loft([hexa(74, 60), hexa(58, h * .40), hexa(46, h * .76), hexa(60, h * .80)], "wall_a", "roof_a")
    for z in (.30, .52, .70):
        r = 70 - 26 * z
        g.loft([hexa(r + 3, h * z), hexa(r + 3, h * z + 12)], "accent", "roof_b")
    g.loft([hexa(34, h * .80), hexa(42, h * .85), hexa(42, h * .91), hexa(30, h * .94)], "lamp", None)
    g.loft([hexa(56, h * .94), hexa(50, h * .96), hexa(8, h)], "metal", "metal")
    for a in hexa(52, 0):
        g.beam([(a[0], a[1], h * .80), (a[0] * 1.02, a[1] * 1.02, h * .87), (a[0] * .98, a[1] * .98, h * .945)], 7, 7)
    for a in hexa(165, 0, turn=30):
        g.beam([(a[0], a[1], 40), (a[0] * .62, a[1] * .62, 120), (a[0] * .40, a[1] * .40, 190)], 13, 16)
    api.add("long_lamp", g)


def the_common_roof(api, lm):
    """Seven joined hexagonal halls under pitched roofs, open on every side, with lit ridges."""
    g, r = api.Geo(2), lm["r"]
    s = r * .36
    for i, (cx, cy) in enumerate([(0, 0)] + [(s * 1.76 * math.cos(math.radians(60 * k + 30)), s * 1.76 * math.sin(math.radians(60 * k + 30))) for k in range(6)]):
        h = lm["h"] * (1.0 if i == 0 else .62)
        g.loft([hexa(s * .94, 0, cx, cy), hexa(s * .94, h * .42, cx, cy)], "wall_a", None)
        g.loft([hexa(s * 1.03, h * .40, cx, cy), hexa(s * 1.03, h * .46, cx, cy), hexa(s * .30, h * .92, cx, cy)], "roof_a" if i % 2 else "roof_b", None)
        g.loft([hexa(s * .30, h * .90, cx, cy), hexa(s * .30, h * .98, cx, cy)], "lamp", None)
        g.loft([hexa(s * .34, h * .97, cx, cy), hexa(s * .05, h * 1.06, cx, cy)], "accent", "metal")
    api.add("common_roof", g)
