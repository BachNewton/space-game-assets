"""python ui/build/marks.py : three drafts of a mark for the game, into ui/marks/. They hold no name, because the game has none yet.

Each is one or two solid shapes on a grid of 512, so it can be cut, cast or painted in a single color and still be read at 16 px.
<id>.svg takes the color of its surroundings; <id>_icon.svg is the app icon, a full square, because every platform rounds its own corners.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from browser import browser

OUT = os.path.join(HERE, "..", "marks")
C = {k: v["value"] for k, v in json.load(open(os.path.join(HERE, "..", "tokens.json"), encoding="utf-8"))["color"].items()}
n = lambda v: f"{round(v, 1):g}"
disc = lambda x, y, r: f"M{n(x - r)} {n(y)}a{n(r)} {n(r)} 0 1 0 {n(2 * r)} 0a{n(r)} {n(r)} 0 1 0 {n(-2 * r)} 0z"


def open_port(turn=45, big=196, small=134, half=82):
    """A ring with a way in, whose sides run straight towards whoever is coming."""
    t = math.radians(turn)
    at = lambda r, side: (256 + math.sqrt(r * r - half * half) * math.cos(t) - side * half * math.sin(t), 256 - math.sqrt(r * r - half * half) * math.sin(t) - side * half * math.cos(t))
    (a, b), (c, d), (e, f), (g, h) = at(big, 1), at(big, -1), at(small, -1), at(small, 1)
    return f"M{n(a)} {n(b)}A{big} {big} 0 1 0 {n(c)} {n(d)}L{n(e)} {n(f)}A{small} {small} 0 1 1 {n(g)} {n(h)}z"


def first_light(r=198, horizon=66, gap=26):
    """A disc, parted by a horizon; a beam of light, left out of the upper part, opens upwards from it."""
    edge = lambda y: math.sqrt(r * r - y * y)
    up, low = horizon - gap / 2, horizon + gap / 2
    foot, a0, a1 = -52, math.radians(17), math.radians(32)              # where the beam starts, and its two sides, from straight up

    def rim(x, a):                                                     # where a side of the beam meets the rim
        dx, dy = math.sin(a), -math.cos(a)
        b = x * dx + up * dy
        t = -b + math.sqrt(b * b - (x * x + up * up - r * r))
        return 256 + x + t * dx, 256 + up + t * dy
    (ax, ay), (bx, by) = rim(foot - 8, a0), rim(foot + 8, a1)
    left = f"M{n(256 - edge(up))} {n(256 + up)}A{r} {r} 0 0 1 {n(ax)} {n(ay)}L{n(256 + foot - 8)} {n(256 + up)}z"
    right = f"M{n(256 + edge(up))} {n(256 + up)}A{r} {r} 0 0 0 {n(bx)} {n(by)}L{n(256 + foot + 8)} {n(256 + up)}z"
    return left + right + f"M{n(256 - edge(low))} {n(256 + low)}A{r} {r} 0 0 0 {n(256 + edge(low))} {n(256 + low)}z"


def swing_by():
    """A course that bends around a world and leaves faster than it came. The band has one width, and its ends are cut square."""
    w, x, y, r = 31, 214, 284, 142                                     # half width, center of the bend, its radius
    a0, a1 = math.radians(160), math.radians(28)                      # from where to where the band turns, 0 is right, 90 is down
    P = lambda a, q: (x + q * math.cos(a), y + q * math.sin(a))
    T = lambda a: (-math.sin(a), math.cos(a))                          # the way along the bend
    i0, o0, i1, o1 = P(a0, r - w), P(a0, r + w), P(a1, r - w), P(a1, r + w)
    l0, l1 = 90, 250
    b0, b1 = [T(a0)[k] * l0 for k in (0, 1)], [T(a1)[k] * l1 for k in (0, 1)]
    q = lambda p, v, s: f"{n(p[0] + s * v[0])} {n(p[1] + s * v[1])}"
    return f"M{q(o0, b0, 1)}L{q(o0, b0, 0)}A{r + w} {r + w} 0 0 0 {q(o1, b1, 0)}L{q(o1, b1, -1)}L{q(i1, b1, -1)}L{q(i1, b1, 0)}A{r - w} {r - w} 0 0 1 {q(i0, b0, 0)}L{q(i0, b0, 1)}z"


MARKS = {
    "a_open_port": ("Open port", "A ring with a way in, and somebody arriving. Every ship can dock with every other: the door is open to whoever calls.", [(open_port(), "text"), (disc(256 + 186 * math.cos(math.radians(45)), 256 - 186 * math.sin(math.radians(45)), 50), "own")]),
    "b_first_light": ("First light", "A world from orbit, and a light that goes up from its horizon: a lamp that somebody keeps lit for the ships.", [(first_light(), "text")]),
    "c_swing_by": ("Swing-by", "A course bends around a world and leaves it faster than it came. This is how the ships here really fly.", [(swing_by(), "text"), (disc(214, 284, 72), "own")]),
}


def main():
    os.makedirs(OUT, exist_ok=True)
    for id, (name, why, parts) in MARKS.items():
        plain = "".join(f'<path d="{d}"/>' for d, _ in parts)
        painted = "".join(f'<path d="{d}" fill="{C[c]}"/>' for d, c in parts)
        for end, body in (("", f'<g fill="currentColor">{plain}</g>'), ("_icon", f'<rect width="512" height="512" fill="{C["ink"]}"/><g transform="translate(256 256) scale(.86) translate(-256 -256)">{painted}</g>')):
            open(os.path.join(OUT, id + end + ".svg"), "w", encoding="utf-8", newline="\n").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><title>{name}</title><desc>{why}</desc>{body}</svg>\n')
    page = "<style>body{margin:0}svg{display:block}</style>"
    sizes = (1024, 512, 256, 128, 64, 48, 32, 16)
    with browser() as b:
        p = b.new_page()
        for id in MARKS:
            svg = open(os.path.join(OUT, id + "_icon.svg"), encoding="utf-8").read()
            for s in sizes:
                os.makedirs(os.path.join(OUT, "png"), exist_ok=True)
                p.set_viewport_size(dict(width=s, height=s))
                p.set_content(page + svg.replace("<svg", f'<svg width="{s}" height="{s}"', 1))
                p.screenshot(path=os.path.join(OUT, "png", f"{id}_{s}.png"), timeout=300000)
    print("MARKS", len(MARKS), "sizes", len(sizes))


if __name__ == "__main__":
    main()
