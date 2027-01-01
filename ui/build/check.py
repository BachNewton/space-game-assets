"""python ui/build/check.py : contrast of every text color on its ground, and how far apart the three meaning colors stay for color-blind players. Stops with an error if one fails."""
import json
import os
import sys

import numpy as np

T = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tokens.json"), encoding="utf-8"))
SETS, T = T["color_sets"][:2], T["color"]
rgb = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
lum = lambda c: float(lin(c) @ [.2126, .7152, .0722])
ratio = lambda a, b: (max(lum(a), lum(b)) + .05) / (min(lum(a), lum(b)) + .05)
C = {k: rgb(v["value"]) for k, v in T.items()}
# Machado, Oliveira and Fernandes 2009, full strength, on linear light
EYES = dict(protan=[[.152286, 1.052583, -.204868], [.114503, .786281, .099216], [-.003882, -.048116, 1.051998]],
            deutan=[[.367322, .860646, -.227968], [.280085, .672501, .047413], [-.011820, .042940, .968881]],
            tritan=[[1.255528, -.076749, -.178779], [-.078411, .930809, .147602], [.004733, .691367, .303900]])


def lab(c):
    m = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]]) @ c / [.9505, 1, 1.089]
    f = np.where(m > .008856, np.cbrt(np.maximum(m, 0)), 7.787 * m + 16 / 116)
    return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


bad = 0
for solid, least in ((.9, 7), (.78, 4.5)):
    ground = C["ink"] * solid + (1 - solid)  # the worst case: a pure white picture behind the plate
    for k in ("text", "soft", "own", "caution", "alert"):
        r = ratio(C[k], ground)
        need = least if k in ("text", "soft") else 4.5 if solid == .9 else 3
        bad += r < need
        print(f"{k:8} on ink {solid:.0%} solid over white: {r:5.2f} to 1, needs {need}", "" if r >= need else "FAIL")
for a, b in (("ink", "text"), ("ink", "alert")):
    print(f"{a} on a plate of {b}: {ratio(C[a], C[b]):.2f} to 1")
for one in SETS:
    V = {k: rgb(h) for k, h in one["colors"].items()}
    for k, c in V.items():
        r = ratio(c, C["ink"] * .9 + .1)
        bad += r < 4.5
        print(f"{one['name']}: {k} on ink {r:.2f} to 1", "" if r >= 4.5 else "FAIL")
    for eye, m in EYES.items():
        see = {k: lab(np.clip(np.array(m) @ lin(c), 0, 1)) for k, c in V.items()}
        for a, b in (("own", "caution"), ("own", "alert"), ("caution", "alert")):
            d = np.linalg.norm(see[a] - see[b])
            bad += d < 15
            print(f"{one['name']}, {eye}: {a} and {b} {d:5.1f} apart", "" if d >= 15 else "FAIL")
print("CHECK", "passed" if not bad else f"{bad} failed")
sys.exit(bool(bad))
