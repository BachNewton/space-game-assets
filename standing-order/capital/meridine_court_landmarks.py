"""Landmarks of Meridine Court. Metres around each landmark's centre, ground at z = 0."""


def the_standing_gate(api, lm):
    """A square gate over the main avenue, wide enough to land a ship beneath. Battered piers, one heavy lintel."""
    g = api.Geo(3)
    H, half, pier, deep = 420, 185, 62, 90
    g.box(620, 330, 8, wall="stone_b", cap="paved")
    for s in (-1, 1):
        rings = [api.rect(pier * k + 26 * (1 - z / H), deep * k + 30 * (1 - z / H), z, s * half, 0, 0) for z, k in ((8, 1.22), (30, 1.08), (H - 90, 1.0))]
        g.loft(rings, "wall_b", "roof_b")
        g.box(pier + 14, deep + 14, 9, s * half, 0, 120, wall="glow", cap="roof_b")
        g.box(pier + 14, deep + 14, 9, s * half, 0, 225, wall="glow", cap="roof_b")
        for y in (-1, 1):                      # searchlight turrets on the four corners
            g.lathe([(17, H), (15, H + 26), (11, H + 30), (13, H + 42), (9, H + 48)], 8, s * (half + 14), y * 30, wall="stone_a", cap="lamp")
        for k in range(5):                     # processing halls stepping down to either side
            g.box(34, 120, 46 - k * 7, s * (half + 62 + k * 38), 0, 8, wall="wall_a", cap="roof_a")
    w = 2 * half + pier
    g.loft([api.rect(w, deep, H - 90, 0, 0, 0), api.rect(w + 22, deep + 18, H - 74, 0, 0, 0), api.rect(w + 22, deep + 18, H - 18, 0, 0, 0), api.rect(w - 10, deep - 14, H, 0, 0, 0)], "wall_c", "roof_b", bottom=True)
    g.box(w - 60, deep + 22, 10, 0, 0, H - 80, wall="glow", cap="roof_a")
    for k in range(9):
        g.box(16, deep + 24, 26, (k - 4) * 40, 0, H - 56, wall="accent" if k % 4 == 0 else "dark", cap="roof_b")
    for k in range(7):                         # lit lane on the avenue below
        g.box(9, 20, 1.5, 0, -138 + k * 46, 8, wall="glow", cap="glow")
    api.add("gate", g)


def hall_of_record(api, lm):
    """The archive: a stepped square mass whose every face is shelving, with one square of light in the roof."""
    g = api.Geo(5)
    g.box(620, 560, 10, wall="stone_b", cap="paved")
    z = 10
    for w, d, h, m in ((500, 440, 62, "wall_b"), (400, 340, 50, "wall_a"), (300, 240, 42, "wall_c")):
        g.loft([api.rect(w, d, z, 0, 0, 0), api.rect(w - 14, d - 14, z + h, 0, 0, 0)], m, "roof_a")
        for s in (-1, 1):
            for k in range(int(w // 50)):      # buttresses at strict intervals
                x = (k - (int(w // 50) - 1) / 2) * 50
                g.box(10, 16, h + 5, x, s * (d / 2 - 1), z, wall="stone_a", cap="roof_b")
            for k in range(int(d // 50)):
                y = (k - (int(d // 50) - 1) / 2) * 50
                g.box(16, 10, h + 5, s * (w / 2 - 1), y, z, wall="stone_a", cap="roof_b")
        z += h
    for s in (-1, 1):
        g.box(170, 16, 18, 0, s * 62, z, wall="stone_c", cap="roof_b")
        g.box(16, 140, 18, s * 77, 0, z, wall="stone_c", cap="roof_b")
        for t in (-1, 1):
            g.box(30, 30, 34, s * 280, t * 245, 10, wall="wall_a", cap="accent")
    g.box(138, 108, 4, 0, 0, z, wall="glow", cap="glow")
    api.add("hall", g)
