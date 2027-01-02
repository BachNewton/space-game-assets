"""Short Word, the hand hammer that every Brannoc of a breaching hearth wears at the belt: for hinges, bolts and ice, and for what is closer than the long weapons reach.

    python oathkeepers-anvil/build_short_word.py            writes oathkeepers-anvil/short_word.glb

Forged in one piece with its handle. Square face ahead, wedge behind, and a flat bar that slides out of the butt to pry with: clip Deploy. Origin at the grip, +Y toward the head, +Z ahead, meters.
"""
import os
import sys
import tempfile

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import species as sp  # noqa: E402
from species_clothes import grid_faces, grid_uv, outward, tube, unit  # noqa: E402

rng = np.random.default_rng(11)
SIZE = 1024


def relief(h, deep):
    gy, gx = np.gradient(h * deep * SIZE)
    return ((unit(np.stack([-gx, gy, np.ones_like(h)], -1)) + 1) * 127.5).round().clip(0, 255).astype("uint8")


def noise(*sigma):
    return sum(s * (lambda q: (q - q.mean()) / q.std())(gaussian_filter(rng.normal(size=(SIZE, SIZE)), s, mode="wrap")) for s in sigma) / sum(sigma)


def pictures(tmp):
    """Forged steel, black where the fire left it and bright where it is struck and carried; and oiled leather."""
    scale = noise(3, 9, 30)
    dents = np.clip(-noise(14, 22) - .9, 0, 2)
    cuts = np.zeros((SIZE, SIZE))
    for _ in range(260):
        x, y, a, n = rng.uniform(0, SIZE), rng.uniform(0, SIZE), rng.normal(.4, .5), int(rng.uniform(20, 170))
        t = np.arange(n)
        cuts[(y + t * np.sin(a)).astype(int) % SIZE, (x + t * np.cos(a)).astype(int) % SIZE] = rng.uniform(.3, 1)
    cuts = gaussian_filter(cuts, .7, mode="wrap") * 1.6
    bare = np.clip(.5 + .35 * noise(40, 90) + .5 * cuts, 0, 1)
    c = np.array([.055, .054, .058])[None, None] * (1 + .18 * scale[..., None]) * (1 - bare[..., None]) + np.array([.34, .33, .32])[None, None] * (1 + .06 * scale[..., None]) * bare[..., None]
    steel = dict(color=c, normal=relief(.10 * scale - .5 * dents - .25 * cuts, .0011), rough=.62 - .26 * bare + .05 * scale, metal=np.full_like(bare, .96), ao=1 - .25 * dents)
    grain = noise(1.6, 3)
    worn = np.clip(.45 + .3 * noise(25, 60), 0, 1)
    c = np.array([.050, .027, .017])[None, None] * (1 + .14 * grain[..., None]) * (1 - .5 * worn[..., None]) + np.array([.135, .070, .038])[None, None] * .5 * worn[..., None]
    hide = dict(color=c, normal=relief(.35 * grain, .0011), rough=.68 - .22 * worn + .04 * grain, metal=np.zeros_like(worn), ao=1 - .1 * np.clip(-grain, 0, 1))
    for name, q in (("steel", steel), ("hide", hide)):
        srgb = np.clip(q["color"], 0, 1) ** (1 / 2.2)
        for what, a in (("color", srgb * 255), ("normal", q["normal"]), ("orm", np.stack([q["ao"], q["rough"], q["metal"]], -1).clip(0, 1) * 255)):
            Image.fromarray(a.round().clip(0, 255).astype("uint8")).resize((SIZE, SIZE) if what == "normal" else (512, 512), Image.LANCZOS).save(os.path.join(tmp, f"{name}_{what}.jpg"), quality=92)


def loft(rows, m=40, tile=.16, lean=.35):
    """A solid through rounded rectangles: rows of (center, half x, half y, roundness exponent) with its axis along z."""
    a = np.linspace(0, 2 * np.pi, m, endpoint=False) + np.pi / m
    V = []
    for (x, y, z), hx, hy, e in rows:
        V.append(np.stack([x + hx * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** e, y + hy * np.sign(np.sin(a)) * np.abs(np.sin(a)) ** e, np.full(m, z)], 1))
    V = np.array(V)
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(V, axis=0), axis=2).mean(1))]
    F, uv = grid_faces(len(rows), m, True), grid_uv(run / tile, np.linspace(0, 2 * np.pi * .035 / tile, m + 1), True)
    P = V.reshape(-1, 3)
    return (P, *outward(P, F, uv, (V - V.mean(1, keepdims=True) + 1e-3 * np.sign(np.arange(len(rows)) - len(rows) / 2)[:, None, None] * [0, 0, 1]).reshape(-1, 3)))


def main():
    tmp = tempfile.mkdtemp(prefix="short_word_")
    pictures(tmp)
    g = sp.File()
    pic = lambda n: [g.image(os.path.join(tmp, f"{n}_{k}.jpg")) for k in ("color", "normal", "orm")]  # noqa: E731
    steel, hide = g.material("Forged steel", *pic("steel")), g.material("Hide", *pic("hide"))
    brass, ember = g.material("Brass", factor=(.60, .40, .16), rough=.32, metal=1.0), g.material("Helper (invisible)", factor=(1, 1, 1, 0), mode="BLEND")
    swap = lambda V: np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)               # from this file's axes to those of File.prim: x left, y back, z up  # noqa: E731

    def part(name, pieces, at=(0, 0, 0)):
        prims = {}
        for mat, V, F, uv in pieces:
            prims.setdefault(mat, []).append((V, F, uv))
        out = []
        for mat, qs in prims.items():
            k = np.cumsum([0] + [len(q[0]) for q in qs])
            V, F, uv = swap(np.concatenate([q[0] for q in qs])), np.concatenate([q[1] + a for q, a in zip(qs, k)]), np.concatenate([q[2] for q in qs])
            p = g.prim(V, sp.normals_of(V, F), F, uv, mat, np.ones((len(V), 1)))
            del p["attributes"]["JOINTS_0"], p["attributes"]["WEIGHTS_0"]
            out.append(p)
        g.j["meshes"].append(dict(name=name, primitives=out))
        g.j["nodes"].append(dict(name=name, mesh=len(g.j["meshes"]) - 1, translation=list(at)))

    top = .150                                                               # the middle of the head above the grip
    edge = lambda c, hx, hy, z0, z1, e=.16, b=.0030: [((0, c, z0), hx * .02, hy * .02, e), ((0, c, z0), hx - b, hy - b, e), ((0, c, z0 + b * .35), hx - b * .3, hy - b * .3, e), ((0, c, z0 + b), hx, hy, e), ((0, c, z1 - b), hx, hy, e), ((0, c, z1 - b * .35), hx - b * .3, hy - b * .3, e), ((0, c, z1), hx - b, hy - b, e), ((0, c, z1), hx * .02, hy * .02, e)]  # noqa: E731
    wedge = [((0, top, -.016), .0165, .0200, .24), ((0, top, -.030), .0150, .0205, .24), ((0, top + .001, -.050), .0100, .0225, .22), ((0, top + .002, -.070), .0042, .0250, .20), ((0, top + .002, -.0755), .0014, .0252, .2), ((0, top + .002, -.0760), .0001, .0240, .2)]
    neck = [((0, top, .012), .0160, .0185, .3), ((0, top, .024), .0135, .0155, .5), ((0, top, .034), .0150, .0170, .4), ((0, top, .038), .0190, .0205, .2)]
    body = [(steel, *loft(edge(top, .0185, .0235, -.020, .018))), (steel, *loft(wedge[::-1])), (steel, *loft(neck)), (steel, *loft(edge(top, .0205, .0220, .036, .062, b=.0036)))]
    y = np.linspace(-.118, top - .016, 40)                                     # the handle, flat like a hand's hold
    flat = lambda P, k=.78: P * [k, 1, 1]  # noqa: E731
    V, F, uv = tube(np.stack([0 * y, y, 0 * y], 1), .0125 + .0035 * np.clip((y - .07) / .06, 0, 1) ** 2, tile=.16, k=24, ends=False)
    body.append((steel, flat(V), F, uv))
    u = np.linspace(-.100, .062, 150)                                          # leather, wound round and round
    V, F, uv = tube(np.stack([0 * u, u, 0 * u], 1), .0148 + .0010 * np.cos(2 * np.pi * u / .062) * 0 + .0006 * np.exp(-((u - .05) / .01) ** 2), tile=.06, k=40, ends=False)
    ang = np.arctan2(V[:, 0], V[:, 2])
    wound = ((V[:, 1] / .0135 + ang / (2 * np.pi)) % 1)
    V = flat(V * np.stack([1 + .085 * np.minimum(1, 6 * np.minimum(wound, 1 - wound))] * 3, 1) * [1, 0, 1] + V * [0, 1, 0])
    body.append((hide, V, F, uv))
    for at, r, h in ((-.104, .0168, .0050), (.066, .0166, .0045), (-.120, .0160, .0060)):
        q = np.array([-1, -.9, -.5, .5, .9, 1])[:, None] * [0, h, 0] + [0, at, 0]
        V, F, uv = tube(q, r * np.array([.60, .96, 1, 1, .96, .60]), k=28, ends=False)
        body.append((brass, flat(V, .82), F, uv))
    body.append((brass, *tube(np.array([[0, -.120, 0]]) + np.stack([0 * (a := np.linspace(0, 2 * np.pi, 25)), -.009 + .0075 * np.cos(a), .0135 + .0075 * np.sin(a)], 1), .0013, k=8, ends=False)))
    part("ShortWordBody", body)
    bar = [((0, 0, z), hx, hy, .2) for z, hx, hy in ((-.060, .0001, .0078), (-.0595, .0010, .0082), (-.050, .0030, .0080), (-.010, .0036, .0074), (.040, .0036, .0074), (.040, .0001, .001))]
    V, F, uv = loft(bar)
    part("ShortWordBar", [(steel, V[:, [0, 2, 1]], F, uv)], at=(0, -.084, 0))

    def box(name, lo, hi):
        lo, hi = np.array(lo, float), np.array(hi, float)
        V = np.array([[(lo, hi)[i >> k & 1][k] for k in range(3)] for i in range(8)])
        F = np.array([[0, 2, 3, 1], [4, 5, 7, 6], [0, 1, 5, 4], [2, 6, 7, 3], [0, 4, 6, 2], [1, 3, 7, 5]])
        part(name, [(ember, V, F, np.zeros((6, 4, 2)) + np.array([[0, 0], [1, 0], [1, 1], [0, 1]]))])
    box("Collision_ShortWordHead", (-.021, top - .026, -.076), (.021, top + .026, .062))
    box("Collision_ShortWordHandle", (-.014, -.126, -.018), (.014, top - .026, .018))
    for name, at in (("Grip_Main", (0, 0, 0)), ("Tip", (0, top, .062)), ("Tip_Wedge", (0, top, -.076)), ("Holster", (0, top - .035, 0))):
        g.j["nodes"].append(dict(name=name, translation=list(at), **(dict(rotation=[0, 1, 0, 0]) if name == "Tip_Wedge" else {})))
    i = next(k for k, n in enumerate(g.j["nodes"]) if n["name"] == "ShortWordBar")
    t, y_ = np.array([0, .10, .22, .30]), np.array([-.084, -.088, -.146, -.142])
    g.j["animations"] = [dict(name="Deploy", samplers=[dict(input=g.acc(t, "SCALAR", span=True), output=g.acc(np.stack([0 * y_, y_, 0 * y_], 1), "VEC3"), interpolation="LINEAR")], channels=[dict(sampler=0, target=dict(node=i, path="translation"))])]
    g.j["nodes"].append(dict(name="ShortWord", children=list(range(len(g.j["nodes"])))))
    g.j["scenes"][0]["nodes"] = [len(g.j["nodes"]) - 1]
    for k in ("skins",):
        if not g.j.get(k):
            g.j.pop(k, None)
    out = os.path.join(HERE, "short_word.glb")
    g.save(out)
    print("SHORT WORD", sum(g.j["accessors"][p["indices"]]["count"] // 3 for m in g.j["meshes"] for p in m["primitives"]), "triangles", round(os.path.getsize(out) / 2 ** 20, 2), "MB")


if __name__ == "__main__":
    main()
