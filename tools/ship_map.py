"""Draws the wall maps of any ship or station from its layout file: one picture per deck, in the culture's own style.

    python tools/ship_map.py <ship folder> <out folder> [--style style.json]

Writes map_<deck id>.png and maps.json. Each picture shows its own deck large and every other deck small, with the rooms named. The "you are
here" mark is not part of the picture: the game moves a mark over it. maps.json says where a place in the ship lies on each picture:

    u = here["u0"] + y * here["per_m"][0],  v = here["v0"] + x * here["per_m"][1]       (x and y of the layout; u and v from 0 to 1, from the lower left)

`decks[<deck>]["here"]` holds those numbers for the deck drawn large, and `["others"][<deck>]` for each small one.

A style is a dictionary; what it leaves out comes from PLAIN. STYLES holds the cultures that have one; --style reads one from a file.
    size        pixels, width and height                 back, panel, ink, soft, line, accent    colors as [r, g, b]
    font, bold  font files                               rooms        color by kind of room ("other" for the rest)
    corner      how round rooms are drawn, in meters     decks        color of each deck, as on its walls; otherwise the accent
    glyphs      strokes of the culture's own script, written small under the titles (see common-resolve/console_pictures.py)
    hull        shapes cut at each deck to show the hull: {"ball": [x, y, z, r]}, {"tube": [x, z, r, y0, y1]}, {"block": [half width, y0, y1]}
    dome        {"tube"} only: how far its ends round off
    bow         "left" or "right": which way the ship's front points on the wall
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAIN = dict(size=[2400, 1500], back=[242, 243, 245], panel=[228, 231, 235], ink=[24, 30, 40], soft=[110, 120, 134], line=[150, 160, 174], accent=[40, 90, 170], font="bahnschrift.ttf",
             bold="bahnschrift.ttf", rooms={"other": [190, 200, 212], "hallway": [255, 255, 255]}, corner=.5, decks={}, glyphs=[], hull=[], bow="left", glow=0)
STYLES = {
    "common-resolve": dict(
        back=[8, 18, 36], panel=[14, 32, 62], ink=[226, 240, 255], soft=[126, 168, 222], line=[48, 92, 158], accent=[255, 190, 104], glow=.25, corner=.9,
        rooms=dict(hallway=[214, 226, 240], lift=[255, 190, 104], ladder=[255, 190, 104], bridge=[58, 122, 204], briefing=[58, 122, 204], engine=[186, 104, 50], medical=[44, 140, 142], counsel=[70, 124, 152],
                   commons=[70, 138, 84], science_lab=[86, 104, 186], crew_quarters=[150, 104, 66], officer_quarters=[150, 104, 66], transporter=[58, 122, 204], security=[96, 110, 132],
                   cargo=[96, 110, 132], airlock=[40, 92, 150], other=[96, 110, 132]),
        decks=dict(Deck_01=[150, 164, 184], Deck_02=[72, 168, 152], Deck_03=[74, 146, 236], Deck_04=[204, 142, 88], Deck_05=[92, 190, 236], Deck_06=[226, 122, 58]),
        glyphs="04 00 20|00 20 24 04|00 04 24 M12 22|10 14 M02 22|00 24 M20 11|04 02 11 22 24|00 20 22 02 04|00 04 M20 24 M02 22|20 00 04 24|00 22 04|04 00 22 20 24|10 12 04 M12 24".split("|"),
        hull=[{"ball": [0, -73.8, 0, 33]}, {"tube": [0, 0, 4.9, -43, 14]}, {"block": [22, 13.5, 77.6]}]
        + [{"tube": [19.6 * math.cos(math.radians(a)), 19.6 * math.sin(math.radians(a)), 9, -28, 6], "dome": 5.6} for a in range(0, 360, 60)]),
}


def nice(name):
    w = name.replace("Room_", "").replace("_", " ").split()
    if w[-1].isdigit():
        w[-1] = str(int(w[-1]))
    return " ".join([w[0]] + [q.lower() for q in w[1:]])


class Map:
    K = 2                                         # drawn this much larger, then shrunk, for smooth edges

    def __init__(self, ship, style):
        self.plan = json.load(open(f"{ROOT}/floor-plans/{ship}.json", encoding="utf8"))
        self.st = {**PLAIN, **style}
        self.st["rooms"] = {**PLAIN["rooms"], **self.st["rooms"]}
        self.floors = {d["id"]: d["floor"] for d in self.plan["decks"]}
        self.parts = self.plan["rooms"] + self.plan["connectors"]
        self.rng = np.random.default_rng(4)

    def font(self, size, bold=False):
        return ImageFont.truetype(self.st["bold" if bold else "font"], round(size * self.K))

    def on(self, deck):
        """Rooms and connectors on a deck, and the upper parts of tall rooms from below."""
        z = self.floors[deck]
        own = [r for r in self.parts if deck in r.get("stops", [r.get("deck")])]
        tall = [r for r in self.parts if "stops" not in r and r["deck"] != deck and r.get("floor", self.floors[r["deck"]]) < z + .5 and r.get("floor", self.floors[r["deck"]]) + r["height"] > z + 1.5]
        return own, tall

    def cut(self, deck):
        """The hull at waist height: outlines in the layout's x and y."""
        z, out = self.floors[deck] + 1.2, []
        for h in self.st["hull"]:
            if "ball" in h:
                x, y, c, r = h["ball"]
                if abs(z - c) < r:
                    q = math.sqrt(r * r - (z - c) ** 2)
                    out.append([(x + q * math.cos(a), y + q * math.sin(a)) for a in np.linspace(0, math.tau, 120)])
            elif "tube" in h:
                x, c, r, y0, y1 = h["tube"]
                if abs(z - c) < r:
                    q, d = math.sqrt(r * r - (z - c) ** 2), h.get("dome", 0)
                    side = [(q, y0 + d), (q, y1 - d)]
                    if d:
                        side = [(q * math.sin(a), y0 + d - d * 1.9 * math.cos(a)) for a in np.linspace(0, math.pi / 2, 14)] + [(q * math.sin(a), y1 - d + d * 1.9 * math.cos(a)) for a in np.linspace(math.pi / 2, 0, 14)]
                    out.append([(x + a, b) for a, b in side] + [(x - a, b) for a, b in reversed(side)])
            else:
                w, y0, y1 = h["block"]
                out.append([(w, y0), (w, y1), (-w, y1), (-w, y0)])
        return out

    def script(self, x, y, words, h, c):
        for n in words:
            for _ in range(n if self.st["glyphs"] else 0):
                for part in self.st["glyphs"][int(self.rng.integers(len(self.st["glyphs"])))].split("M"):
                    p = [((x + int(a[0]) * h * .24) * self.K, (y + int(a[1]) * h / 4) * self.K) for a in part.split()]
                    self.g.line(p, fill=tuple(c), width=max(2, round(h * .12 * self.K)), joint="curve")
                x += h * .72
            x += h * .5
        return x

    def text(self, x, y, s, size, c, anchor="lm", bold=False, halo=None):
        self.g.text((x * self.K, y * self.K), s, font=self.font(size, bold), fill=tuple(c), anchor=anchor, stroke_width=round(size * .14 * self.K) if halo else 0, stroke_fill=tuple(halo) if halo else None)

    def rounded(self, pts, at, s):
        """An outline with round corners, in pixels."""
        r, out, P = self.st["corner"], [], [np.array(p, float) for p in pts]
        for a, b, c in zip([P[-1]] + P[:-1], P, P[1:] + P[:1]):
            u, v = a - b, c - b
            q = min(r, np.linalg.norm(u) * .4, np.linalg.norm(v) * .4)
            p0, p1 = b + u / np.linalg.norm(u) * q, b + v / np.linalg.norm(v) * q
            out += [tuple(x * self.K for x in at(*((1 - t) ** 2 * p0 + 2 * t * (1 - t) * b + t * t * p1))) for t in np.linspace(0, 1, 7)]
        return out

    def deck(self, deck, at, s, size, box):
        """One deck. at: layout to pixels; s: pixels per meter; size: lettering of the room names; box: where names may go."""
        st, K, g = self.st, self.K, self.g
        mix = lambda a, b, t: tuple(round(p + (q - p) * t) for p, q in zip(a, b))     # noqa: E731
        for shape in self.cut(deck):
            g.polygon([tuple(v * K for v in at(*p)) for p in shape], fill=mix(st["back"], st["panel"], .75), outline=tuple(st["line"]), width=2 * K)
        own, tall = self.on(deck)
        for r in tall:
            g.polygon(self.rounded(r["outline"], at, s), fill=mix(st["panel"], st["line"], .25), outline=tuple(st["line"]), width=K)
        hue = lambda r: st["rooms"].get(r["kind"], st["rooms"]["other"])     # noqa: E731
        for r in sorted(own, key=lambda r: r["kind"] == "hallway", reverse=True):
            g.polygon(self.rounded(r["outline"], at, s), fill=tuple(hue(r)), outline=mix(hue(r), (255, 255, 255), .45), width=max(2, round(s * .16)) * K // 2)
        for d in self.plan["doors"]:                                     # a door is a short pale bar across the wall
            if d["deck"] != deck:
                continue
            x, y = d["at"]
            w = d.get("width", 1.2) / 2
            r = next(p for p in self.parts if p["id"] in d["between"] and "Hallway" in p["id"]) if any("Hallway" in i for i in d["between"]) else self.parts[0]
            near = None                                                  # it lies along the nearest wall
            for a, b in zip(r["outline"], r["outline"][1:] + r["outline"][:1]):
                a, b = np.array(a, float), np.array(b, float)
                if np.linalg.norm(b - a) > .1:
                    q = a + np.clip((np.array((x, y)) - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1) * (b - a)
                    near = min(near or (9e9, 0), (float(np.hypot(*(q - (x, y)))), tuple((b - a) / np.linalg.norm(b - a) * w)))
            e = near[1]
            g.line([tuple(v * K for v in at(x - e[0], y - e[1])), tuple(v * K for v in at(x + e[0], y + e[1]))], fill=tuple(st["accent"]), width=max(3, round(s * .34)) * K)
        for p in self.plan.get("ports", []):
            if p["deck"] == deck and "around" not in p:
                x, y = at(*p["at"])
                r = max(7, s * .8)
                g.ellipse([(x - r) * K, (y - r) * K, (x + r) * K, (y + r) * K], outline=tuple(st["accent"]), width=3 * K, fill=tuple(st["back"]))
                self.notes.append((x, y, "Docking port"))
        taken, out = [], []
        doors = {i for d in self.plan["doors"] if d["deck"] == deck for i in d["between"]}
        for r in sorted(own + [r for r in tall if r["id"] in doors], key=lambda r: -np.ptp([p[0] for p in r["outline"]]) * np.ptp([p[1] for p in r["outline"]])):
            if r["kind"] == "hallway":
                continue
            q = np.array([at(*p) for p in r["outline"]])
            lo, hi = q.min(0), q.max(0)
            c, name = self.middle(q), nice(r["id"])
            done = False
            for z in np.arange(size, max(13, size * .58) - .1, -1):
                for lines in ([name], name.split(" ") if " " in name else []):
                    f = self.font(z)
                    w = max((f.getlength(t) for t in lines), default=1e9) / K
                    if w < hi[0] - lo[0] - 8 and len(lines) * z * 1.15 < hi[1] - lo[1] - 4:
                        for i, t in enumerate(lines):
                            self.text(c[0], c[1] + (i - (len(lines) - 1) / 2) * z * 1.15, t, z, (255, 255, 255) if sum(hue(r)) < 420 or st["glow"] else st["ink"], "mm")
                        done = True
                        break
                if done:
                    break
            if not done:
                out.append((c, lo, hi, name))
            taken.append((lo, hi))
        out += [(np.array((x, y)), np.array((x - 8, y - 8)), np.array((x + 8, y + 8)), t) for x, y, t in self.notes]
        self.notes.clear()
        zone = [(np.array(at(*p)),) for r in own for p in r["outline"]]
        mid = np.mean([z[0][1] for z in zone])
        z, spots = max(15, size * .72), []
        for c, lo, hi, name in sorted(out, key=lambda q: q[0][0]):         # a name that doesn't fit stands beside the room, on a thin line
            w = self.font(z).getlength(name) / K
            best = None
            others = [q[0][0] for q in out if abs(q[0][0] - c[0]) > 6]
            tries = [(up, side, x) for up in range(30) for side in ((-1, 1) if c[1] <= mid else (1, -1)) for x in (c[0], c[0] - w * .4, c[0] + w * .4, c[0] - w / 2 - 2, c[0] + w / 2 + 2)]
            for kind in (0, 1):                                          # first without standing in the way of another name's line
                for up, side, x in tries:
                    y = (lo[1] - z * .9 - up * z * .55) if side < 0 else (hi[1] + z * .9 + up * z * .55)
                    a, b = np.array((x - w / 2 - 5, y - z * .62)), np.array((x + w / 2 + 5, y + z * .62))
                    if a[0] < box[0] or b[0] > box[2] or a[1] < box[1] or b[1] > box[3] or not kind and any(a[0] < q < b[0] for q in others):
                        continue
                    thin = np.array((c[0] - 2, min(hi[1], y))), np.array((c[0] + 2, max(lo[1], y)))
                    if all((b < p).any() or (a > q).any() for p, q in taken + spots + self.streets(own, at)) and all((thin[1] < p).any() or (thin[0] > q).any() for p, q in spots):
                        best = x, y, a, b, side
                        break
                if best:
                    break
            if not best:
                continue
            x, y, a, b, side = best
            spots += [(a, b), (np.array((c[0] - 3, min(c[1], y))), np.array((c[0] + 3, max(c[1], y))))]
            g.line([(c[0] * K, c[1] * K), (c[0] * K, (y - side * z * .6) * K)], fill=tuple(st["soft"]), width=K)
            g.ellipse([(c[0] - 3) * K, (c[1] - 3) * K, (c[0] + 3) * K, (c[1] + 3) * K], fill=tuple(st["ink"]))
            self.text(x, y, name, z, st["ink"], "mm", halo=st["back"])

    @staticmethod
    def middle(q):
        """Where a name sits best in an outline: the middle, or for a bent room the widest place."""
        a, b = q, np.roll(q, -1, 0)

        def deep(p):
            hit = ((a[:, 1] > p[1]) != (b[:, 1] > p[1])) & (p[0] < (b[:, 0] - a[:, 0]) * (p[1] - a[:, 1]) / np.where(b[:, 1] == a[:, 1], 1e-9, b[:, 1] - a[:, 1]) + a[:, 0])
            t = np.clip(((p - a) * (b - a)).sum(1) / np.maximum(((b - a) ** 2).sum(1), 1e-9), 0, 1)
            return (1 if hit.sum() % 2 else -1) * np.linalg.norm(a + t[:, None] * (b - a) - p, axis=1).min()
        lo, hi = q.min(0), q.max(0)
        mid = (lo + hi) / 2
        best = max((np.array((x, y)) for x in np.linspace(lo[0], hi[0], 25)[1:-1] for y in np.linspace(lo[1], hi[1], 25)[1:-1]), key=deep)
        return mid if deep(mid) > .7 * deep(best) else best

    @staticmethod
    def streets(own, at):
        """Rough boxes over the hallways, so that no name lies on one: each outline cut into its upright and level parts."""
        out = []
        for r in own:
            if r["kind"] == "hallway":
                P = r["outline"]
                xs, ys = sorted({p[0] for p in P}), sorted({p[1] for p in P})
                for x0, x1 in zip(xs, xs[1:]):
                    for y0, y1 in zip(ys, ys[1:]):
                        cx, cy, hit = (x0 + x1) / 2, (y0 + y1) / 2, False
                        for (a, b), (c, d) in zip(P, P[1:] + P[:1]):
                            if (b > cy) != (d > cy) and cx < (c - a) * (cy - b) / (d - b) + a:
                                hit = not hit
                        if hit:
                            q = np.array([at(x0, y0), at(x1, y1)])
                            out.append((q.min(0), q.max(0)))
        return out

    def extent(self, deck):
        P = np.array([p for r in self.on(deck)[0] for p in r["outline"]], float)
        return P.min(0), P.max(0)

    def draw(self, deck):
        """The picture of one deck's wall map, and where places lie on it."""
        st, K = self.st, self.K
        W, H = st["size"]
        self.im = Image.new("RGB", (W * K, H * K), tuple(st["back"]))
        self.g, self.notes = ImageDraw.Draw(self.im), []
        g, hue = self.g, lambda d: st["decks"].get(d, st["accent"])
        names = {d["id"]: d["name"] for d in self.plan["decks"]}
        order = sorted(self.floors, key=lambda d: -self.floors[d])
        g.rectangle([0, 0, 26 * K, H * K], fill=tuple(hue(deck)))          # the deck's own color, as on its walls
        self.text(70, 62, names[deck], 62, st["ink"], bold=True)
        x = 90 + self.font(62, True).getlength(names[deck]) / K
        self.script(x, 46, (5, 3, 6), 26, st["line"])
        self.text(W - 60, 52, self.plan["ship"].replace("-", " ").title(), 40, st["soft"], "rm")
        g.line([(70 * K, 112 * K), ((W - 60) * K, 112 * K)], fill=tuple(st["line"]), width=3 * K)

        sign = 1 if st["bow"] == "left" else -1                         # seen from above: with the bow to the left, port is down
        cuts = [p for s in self.cut(deck) for p in s] + [p for r in self.parts for p in r["outline"]]
        P = np.array(cuts, float)
        (x0, y0), (x1, y1) = P.min(0), P.max(0)
        top, big = 140, 800
        s = min((W - 150) / (y1 - y0), big / (x1 - x0))
        cx, cy, mx, my = W / 2 + 10, top + big / 2, (y0 + y1) / 2, (x0 + x1) / 2

        def frame(cx, cy, mx, my, s):
            at = lambda x, y: (cx + sign * (y - mx) * s, cy + sign * (x - my) * s)     # noqa: E731
            return at, dict(u0=(cx - sign * mx * s) / W, v0=1 - (cy - sign * my * s) / H, per_m=[sign * s / W, -sign * s / H])
        at, here = frame(cx, cy, mx, my, s)
        self.deck(deck, at, s, 30, (60, top - 14, W - 50, top + big + 8))
        others, low = [d for d in order if d != deck], top + big + 22
        g.line([(70 * K, low * K), ((W - 60) * K, low * K)], fill=tuple(st["line"]), width=2 * K)
        size = {d: (self.extent(d)[1] - self.extent(d)[0])[::-1] for d in others}
        room = H - low - 130
        small = min(13, (W - 130 - 24 * (len(others) - 1) - sum(max(0, 250 - v[0] * 6) + 30 for v in size.values())) / sum(v[0] for v in size.values()), room / max(v[1] for v in size.values()))
        wide = {d: max(size[d][0] * small + 30, 250) for d in others}
        gap = (W - 130 - sum(wide.values())) / max(1, len(others) - 1)
        x, rest = 70, {}
        for d in others:
            (a0, b0), (a1, b1) = self.extent(d)
            at, rest[d] = frame(x + wide[d] / 2, low + 78 + room / 2, (b0 + b1) / 2, (a0 + a1) / 2, small)
            layer, self.im = self.im, self.im.copy()                     # a card of its own
            self.g = ImageDraw.Draw(self.im)
            self.deck(d, at, small, 21, (x, low + 66, x + wide[d], H - 20))
            card = [round(v * K) for v in (x - 4, low + 62, x + wide[d] + 4, H - 24)]
            stencil = Image.new("L", self.im.size)
            ImageDraw.Draw(stencil).rounded_rectangle(card, 16 * K, fill=255)
            self.g.rounded_rectangle(card, 16 * K, outline=tuple(st["line"]), width=2 * K)
            layer.paste(self.im, (0, 0), stencil)
            self.im, self.g = layer, ImageDraw.Draw(layer)
            self.g.rounded_rectangle([x * K, (low + 20) * K, (x + 10) * K, (low + 50) * K], 3 * K, fill=tuple(hue(d)))
            self.text(x + 20, low + 36, names[d], 26, st["ink"])
            x += wide[d] + gap
        im = self.im.resize((W, H), Image.LANCZOS)
        if st["glow"]:
            soft = im.resize((W // 4, H // 4)).filter(ImageFilter.GaussianBlur(3)).resize((W, H), Image.BICUBIC)
            im = Image.fromarray(np.clip(np.asarray(im, float) + st["glow"] * np.clip(np.asarray(soft, float) - st["back"], 0, None) * .6, 0, 255).astype(np.uint8))
        return im, dict(here=here, others=rest, size=[W, H])


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    ship, out = a[0].strip("/\\"), a[1]
    style = json.load(open(a[a.index("--style") + 1], encoding="utf8")) if "--style" in a else STYLES.get(ship, {})
    os.makedirs(out, exist_ok=True)
    m, table = Map(ship, style), {}
    for d in m.plan["decks"]:
        im, where = m.draw(d["id"])
        im.save(os.path.join(out, f"map_{d['id']}.png"))
        table[d["id"]] = dict(picture=f"map_{d['id']}.png", **where)
    json.dump(dict(ship=ship, decks=table), open(os.path.join(out, "maps.json"), "w"), indent=1)
    print(f"{len(table)} maps of {ship} in {out}")


if __name__ == "__main__":
    main()
