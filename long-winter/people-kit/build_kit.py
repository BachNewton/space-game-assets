"""Builds the Hallin people kit with ../../tools/people_kit.py, adding fur styles the shared fur doesn't have.

    PYTHONUTF8=1 python ../../tools/run_blender.py build_kit.py spec.json

The shared "fur" is one even coat. Here the same coat also takes, in the spec's hair settings (metres and degrees):
  waves, depth, swirl    grooves round the face opening: how many, how deep, how far they turn
  crest, crest_wide      ridge from brow to nape         part, part_at     parting, degrees left of the middle
  top                    height on the crown             cheek             tufts that flare from the cheeks
  chin                   beard pushed out at the chin    knot, knot_el     tied knot behind
  braids                 [{path: [[az, el], ...], size}] braids lying on the fur, mirrored
  chin_braid             length of a short braid that hangs from the chin
"""
import os
import runpy
import sys

import numpy as np

TOOLS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools")
sys.path.insert(0, TOOLS)
import face  # noqa: E402
from face import ease, grid, join, rad, way  # noqa: E402

plain = face.Head.hair_part


def rope(c, size, out, knots):
    """A braid along the points c: a tube that swells and narrows, with rounded ends."""
    u = np.linspace(0, 1, len(c))
    tan = np.gradient(c, axis=0)
    tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    side = np.cross(tan, out)
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    up = np.cross(side, tan)
    r = size * (.80 + .30 * np.abs(np.sin(np.pi * knots * u))) * np.sqrt(np.clip(np.minimum(u, 1 - u) / .05, .02, 1)) * (1 - .25 * u)
    sway = size * .22 * np.sin(np.pi * knots * u)
    t = np.linspace(0, 2 * np.pi, 7, endpoint=False)
    v = (c + side * sway[:, None])[:, None] + r[:, None, None] * (np.cos(t)[None, :, None] * side[:, None] + .85 * np.sin(t)[None, :, None] * up[:, None])
    return v.reshape(-1, 3), grid(len(c), 7) + [tuple(range(7)), tuple(range((len(c) - 1) * 7, len(c) * 7))[::-1]]


def fur(self, drop=0):
    h = self.hair
    if h.get("kind") != "fur":
        return plain(self, drop)
    n = 64
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    ax, ex = way(0, h.get("mid", -10)), np.array([1., 0, 0])
    ez = np.cross(ex, ax)
    ez = ez if ez[2] > 0 else -ez

    def coat(d, t, k):
        """Height of the fur in a direction."""
        el, x = np.degrees(np.arcsin(d[..., 2].clip(-1, 1))), np.degrees(np.arcsin(d[..., 0].clip(-1, 1)))
        az = np.abs(np.degrees(np.arctan2(d[..., 0], -d[..., 1])))
        crown = ease(el, 22, 40) * (d[..., 1] < .15) + ease(el, -25, 10) * (d[..., 1] >= .15)
        root = np.sqrt(ease(k, -.012, .07))
        g = 1 + h.get("depth", .16) * np.sin(t * h.get("waves", 18) + h.get("swirl", 2.2) * np.sin(k * 9)) * ease(k, .01, .1) * (1 - ease(k, .82, .98))
        up = h["thick"] * g
        up = up + h.get("crest", 0) * np.exp(-(x / h.get("crest_wide", 11)) ** 2) * crown + h.get("top", 0) * ease(el, 40, 80)
        up = up + h.get("cheek", 0) * np.exp(-((az - 66) / 19) ** 2 - ((el + 24) / 17) ** 2) + h.get("chin", 0) * np.exp(-(az / 26) ** 2 - ((el + 50) / 11) ** 2)
        if h.get("part"):
            up = up * (1 - h["part"] * np.exp(-((x - h.get("part_at", 14)) / 4.2) ** 2) * ease(el, 26, 38) * (d[..., 1] < .55))
        low = 1 - .72 * ease(-el, 50, 66)
        return np.maximum(up * root * low, .0055 * root)

    rows = []
    for i, k in enumerate(np.concatenate([[0, .012, .035, .07], np.linspace(.12, 1, 20)])):
        a0 = h["face"] * (1 + h.get("tall", .15) * np.sin(t) ** 2)
        a = a0 + (174 - a0) * k
        d = np.cos(rad(a))[:, None] * ax + np.sin(rad(a))[:, None] * (np.cos(t)[:, None] * ex + np.sin(t)[:, None] * ez)
        lift = coat(d, t, k) - (.004 if i == 0 else 0)
        rows.append(self.jaw_drop(d * (self.radius(d) + lift)[:, None], drop))
    e = (len(rows) - 1) * n
    items = [(np.concatenate(rows + [rows[-1].mean(0, keepdims=True)]), grid(len(rows), n) + [(e + (j + 1) % n, e + n, e + j) for j in range(n)])]
    for b in h.get("braids", []):
        p = np.array(b["path"], float)
        s = np.linspace(0, len(p) - 1, 30)
        for m in (1, -1) if b.get("mirror", True) else (1,):
            q = np.stack([np.interp(s, range(len(p)), way(m * p[:, 0], p[:, 1])[:, i]) for i in range(3)], 1)
            w = np.hanning(11) / np.hanning(11).sum()
            q = np.stack([np.convolve(np.concatenate([2 * z[0] - z[5:0:-1], z, 2 * z[-1] - z[-2:-7:-1]]), w, "valid") for z in q.T], 1)
            q /= np.linalg.norm(q, axis=1, keepdims=True)
            low = 1 - .72 * ease(-np.degrees(np.arcsin(q[:, 2])), 50, 66)
            c = q * (self.radius(q) + h["thick"] * low + b["size"] * b.get("rise", .35))[:, None]
            v, f = rope(c, b["size"], q, b.get("knots", 8))
            items.append((self.jaw_drop(v, drop), f))
    if h.get("knot"):
        c = self.on(180, h.get("knot_el", 24), h["thick"] + h["knot"] * .55)
        u, p = np.meshgrid(np.linspace(0, 2 * np.pi, 28, endpoint=False), np.linspace(.03, np.pi - .03, 12))
        r = h["knot"] * (1 + .07 * np.sin(u * 7 + p * 3))
        items.append((c + np.stack([r * np.sin(p) * np.cos(u), .85 * r * np.cos(p), r * np.sin(p) * np.sin(u)], -1).reshape(-1, 3), grid(12, 28)))
    if h.get("chin_braid"):
        top = self.on(0, -49, h["thick"] * .7 + h.get("chin", 0) * .8)
        u = np.linspace(0, 1, 24)[:, None]
        c = top + np.concatenate([0 * u, -.012 * np.sin(u * np.pi / 2), .010 - (h["chin_braid"] + .010) * u], 1)
        v, f = rope(c, .0155, np.tile([0., -1, 0], (24, 1)), 4)
        items.append((v + np.array([0, .15 * drop, -drop]), f))
    return join(items)


face.Head.hair_part = fur
if __name__ == "__main__":
    runpy.run_path(os.path.join(TOOLS, "people_kit.py"), run_name="__main__")
