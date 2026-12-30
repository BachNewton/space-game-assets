"""First Nursery's landmark, built by tools/capital_city.py. Metres, ground at z = 0."""
import math

import numpy as np


def the_first_nursery(api, lm):
    """Two courses of storm shells, parted, round a tower of lit terraces; a small pale office above them all."""
    r, h = lm["r"], lm["h"]
    court = api.Geo(1)
    twelve = lambda k, z: [(k * r * math.cos(math.tau * i / 12), k * r * math.sin(math.tau * i / 12), z) for i in range(12)]
    court.loft([twelve(1.0, 0), twelve(1.0, 8), twelve(.95, 11)], "dark", "stone_c")
    court.loft([twelve(.80, 11), twelve(.77, 26)], "stone_b", "stone_c")
    api.add("court", court)
    zs, rs = [0, .10, .30, .50, .70, .86, .95], [.40, .50, .60, .56, .43, .27, .15]
    rad = lambda q: float(np.interp(q, zs, rs)) * r
    core = api.Geo(2)                                       # terraces: a dark sill and a lit band on every floor that shows
    n = 24
    circle = lambda k, z: [(k * math.cos(math.tau * i / n), k * math.sin(math.tau * i / n), z) for i in range(n)]
    floors = 30
    for i in range(floors):
        z0, z1 = 26 + (h * .90 - 26) * i / floors, 26 + (h * .90 - 26) * (i + 1) / floors
        k = rad((z0 + z1) / 2 / h) * .86
        core.loft([circle(k * 1.04, z0), circle(k * 1.04, z0 + 4)], "stone_b", "stone_b")
        core.loft([circle(k, z0 + 4), circle(k, z1 - 2)], "glow" if i % 6 == 5 else "wall_b" if i % 2 else "lamp", "dark")
    api.add("terraces", core)
    blue = api.material("storm shell blue", (.016, .040, .110), .45, .26)
    violet = api.material("storm shell violet", (.055, .022, .110), .45, .28)
    rim = api.Geo(3)
    for course, (z0, z1, lift, turn, half) in enumerate(((.05, .56, 5, math.pi / 6, .43), (.44, .95, 24, 0, .44))):
        for mat in (0, 1):
            g = api.Geo(4 + course * 2 + mat)
            for k in range(6):
                if k % 2 != mat:
                    continue
                a = k * math.pi / 3 + turn
                rows, nx, nz = [], 6, 9
                for i in range(nz + 1):
                    q = i / nz
                    row = []
                    for j in range(nx + 1):
                        s = 2 * j / nx - 1
                        z = (z0 + (z1 - z0) * q * (1 - .22 * abs(s) ** 2.4 * max(0, q - .5) * 2)) * h
                        k_ = rad(z / h) + lift + 26 * (1 - q) ** 2
                        th = a + s * half * (1 - .18 * q)
                        row.append((k_ * math.cos(th), k_ * math.sin(th), z))
                    rows.append(row)
                for i in range(nz):
                    for j in range(nx):
                        f = [rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]]
                        g.face(f, "dark")
                        inner = [(x * .965, y * .965, z) for x, y, z in f]
                        g.face(inner[::-1], "dark")
                for j in range(nx):                         # pale lower lip
                    p, q_ = rows[0][j], rows[0][j + 1]
                    rim.face([(p[0] * .96, p[1] * .96, p[2] - 5), (q_[0] * .96, q_[1] * .96, q_[2] - 5), q_, p], "metal")
            api.add(f"shell_{course}_{mat}", g, material=violet if mat else blue)
    api.add("shell_rims", rim)
    top = api.Geo(9)
    sq = lambda k, z: [(-k, -k * 1.2, z), (k, -k * 1.2, z), (k, k * 1.2, z), (-k, k * 1.2, z)]
    top.loft([sq(.17 * r, h * .90), sq(.13 * r, h * .925)], "stone_b", "stone_b")
    top.loft([sq(.055 * r, h * .925), sq(.045 * r, h * .985), sq(.038 * r, h)], "stone_c", "stone_c")
    api.add("office", top)
    path = api.Geo(10)                                      # twelve lit walks lead out, one to each quarter of the city
    for i in range(12):
        a = math.tau * (i + .5) / 12
        u, v = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        q = [(*(u * r * k + v * w), 12) for k, w in ((.80, -3.5), (.95, -3.5), (.95, 3.5), (.80, 3.5))]
        path.face(q, "glow")
    api.add("walks", path)
