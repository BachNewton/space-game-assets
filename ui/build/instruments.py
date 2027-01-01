"""python ui/build/instruments.py [culture] : what the glass in a ship shows, as ui/instruments/<id>.svg and .png, and instruments.json.

These lie on surfaces in the world: consoles, the chart table, a wrist, a hand scanner, a bed. Each answers one question at a glance, from where a person sits.
The colors come from the people who own the ship, the drawing stays the same, so a player can read any helm. A part with an id moves: instruments.json says
what it stands for and how it goes. Everything else stands still. Drawn 1680 x 800, the shape of a console's glass; the chart table is 1600 x 1600.
A picture fills 80 to 90 % of the height, and its instrument uses the width. Glass that is narrower than the drawing cuts off both ends, so nothing needed
lies within 90 units of them, and for what the captain's small glass shows too (ship, around), within 200.
The touch panels of the desks are here as well: keys_<desk>, sliders and door.
"""
import json
import math
import os
import pathlib
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "..", "instruments")
W, H = 1680, 800
LOOK = dict(human=dict(ink="#CEE8FF", line="#4A9CFF", dim="#265CB0", deep="#102854", look="#FFB85C", act="#FF7A59", back="#050A15"))
LEAST = 56                                      # the smallest lettering: 17 mm high on a console, read from 0.9 m
MADE = {}


class Glass:
    def __init__(self, look, w=W, h=H):
        self.c, self.w, self.h, self.out, self.parts = look, w, h, [], {}

    def put(self, s):
        self.out.append(s)

    def part(self, id, what, moves):
        """Opens a group that the game moves. what: the value; moves: how."""
        self.parts[id] = dict(shows=what, moves=moves)
        self.put(f'<g id="{id}">')
        return self

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.put("</g>")

    def circle(self, x, y, r, c="line", w=6, fill=None, dash=None, op=1):
        self.put(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{self.c.get(fill, "none")}" stroke="{self.c[c] if w else "none"}" stroke-width="{w}"' + (f' stroke-dasharray="{dash}"' if dash else "") + (f' opacity="{op}"' if op < 1 else "") + "/>")

    def path(self, d, c="line", w=6, fill=None, dash=None, op=1):
        self.put(f'<path d="{d}" fill="{self.c.get(fill, "none")}" stroke="{self.c[c] if w else "none"}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"' + (f' stroke-dasharray="{dash}"' if dash else "") + (f' opacity="{op}"' if op < 1 else "") + "/>")

    def line(self, x0, y0, x1, y1, c="line", w=6, dash=None):
        self.path(f"M{x0:.1f} {y0:.1f}L{x1:.1f} {y1:.1f}", c, w, None, dash)

    def arc(self, x, y, r, a0, a1, c="line", w=6, dash=None):
        """Degrees, clockwise from the top."""
        p = lambda a: f"{x + r * math.sin(math.radians(a)):.1f} {y - r * math.cos(math.radians(a)):.1f}"
        self.path(f"M{p(a0)}A{r} {r} 0 {int(a1 - a0 > 180)} 1 {p(a1)}", c, w, None, dash)

    def text(self, x, y, t, size=72, c="ink", at="middle", bold=True):
        assert size >= LEAST, t
        self.put(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" fill="{self.c[c]}" text-anchor="{at}">{t}</text>')

    def ship(self, x, y, k=1.0, c="ink", flat=1.0):
        """Our ship from above as a small sign, bow up, 240 * k high. flat: less than 1 when it is seen at a slant from behind."""
        self.put(f'<g transform="translate({x} {y}) scale({k} {k * flat:.3f})">' + "".join(f'<path d="{d}" fill="{self.c[c]}"/>' for d in OURS.values()) + "</g>")

    def ring(self, x, y, r, c="line", w=6, a0=0, a1=360, dash=None):
        """A circle round us that is seen at a slant from behind and above, r wide to the side. a0, a1: degrees, clockwise from ahead."""
        p = lambda a: f"{x + r * math.sin(math.radians(a)):.1f} {y - r * SLANT * math.cos(math.radians(a)):.1f}"
        m = (a0 + a1) / 2
        self.path(f"M{p(a0)}A{r} {r * SLANT:.1f} 0 0 1 {p(m)}A{r} {r * SLANT:.1f} 0 0 1 {p(a1)}", c, w, None, dash)

    def svg(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}"><style>@font-face{{font-family:W;font-weight:400;src:url(../fonts/WatchkeeperSans-Regular.ttf)}}@font-face{{font-family:W;font-weight:700;src:url(../fonts/WatchkeeperSans-Bold.ttf)}}text{{font-family:W,sans-serif}}</style>'
                f'<rect width="{self.w}" height="{self.h}" fill="{self.c["back"]}"/>\n' + "\n".join(self.out) + "\n</svg>\n")


SLANT = .46                                     # how flat a circle round the ship looks in the pictures that are seen from behind and above


def soft(points, closed=True):
    """A smooth path through points."""
    n, at = len(points), lambda i: points[i % len(points)]
    d = f"M{points[0][0]:.1f} {points[0][1]:.1f}"
    for i in range(n if closed else n - 1):
        a, b, c, e = (at(i + k) for k in (-1, 0, 1, 2))
        if not closed:
            a, e = points[max(i - 1, 0)], points[min(i + 2, n - 1)]
        d += "C" + " ".join(f"{v:.1f}" for v in (b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6, c[0] - (e[0] - b[0]) / 6, c[1] - (e[1] - b[1]) / 6, *c))
    return d + ("z" if closed else "")


def petal(s):
    """One of the three petals that show from above as they rest, half closed. s: 1 starboard, -1 port, 0 the top one."""
    if s:
        out = [(32.9, -115.7), (38.4, -110.1), (42.7, -103.5), (45.5, -96.3), (46.9, -88.6), (46.7, -80.9), (45, -73.3), (41.6, -65.8), (35.7, -58.7)]
        back = [(26.4, -58.7), (24.7, -65.8), (25.2, -73.3), (27.3, -80.9), (28.5, -88.6), (29, -96.3), (28.6, -103.5), (27.3, -110.1), (25.3, -115.7)]
        out, back = ([(s * x, y) for x, y in p] for p in (out, back))
    else:
        out = [(7.6, -115.7), (11.1, -110.1), (14.1, -103.5), (16.6, -96.3), (18.4, -88.6), (19.5, -80.9), (19.8, -73.3), (16.9, -65.8), (9.3, -58.7)]
        back = [(-x, y) for x, y in out[::-1]]
    return soft(out, False) + "L" + soft(back, False)[1:] + "z"


# The Common Resolve from above, bow up, in meters round the middle of the ship: the outline of common-resolve/common_resolve.glb with its petals at rest.
# Another ship puts its own here.
OURS = dict(
    coil="M-4.5 74H4.5V119H-4.5zM-12 74H-9.5V119H-12zM9.5 74H12V119H9.5z" + "".join(f"M-12 {y}H12V{y + 2.4}H-12z" for y in range(81, 120, 7)),
    engines="M-6 6H6V16H15L22.5 20.5V66L14 76H-14L-22.5 66V20.5L-15 16H-6z",
    tanks="M-8 -38H8V-28H24Q29 -28 29 -23V1Q29 6 24 6H-24Q-29 6 -29 1V-23Q-29 -28 -24 -28H-8z",
    sphere="M-14 -104V-112Q-13 -121 0 -121Q13 -121 14 -112V-104A33 33 0 0 1 28 -56L9 -38H-9L-28 -56A33 33 0 0 1 -14 -104z",
    petals=petal(1) + petal(-1) + petal(0))

FORMAT = {          # 3D where height, the far side or depth is part of the question; otherwise 2D. The reason goes into the JSON
    "flight": ("2D", "A direction is a place on the view ahead. Depth would add nothing"),
    "around": ("3D", "Ships stand above and below us too. Flat, a near one overhead looks like a far one ahead"),
    "course": ("3D", "A path bends round worlds and out of their plane"),
    "docking": ("2D", "Two circles that must meet. Depth would hide how far off they are"),
    "ship": ("3D", "One finds the place at once on the ship's own shape, and the far side by turning it"),
    "shields": ("3D", "There are six sides, and over and under are the ones that one forgets"),
    "target": ("3D", "One aims at a part of their ship as it lies right now, and sees what is turned away"),
    "jump": ("2D", "One value that fills up"),
    "drive": ("2D", "A few values against their limits"),
    "power": ("2D", "Shares of a whole are compared best side by side"),
    "signal": ("2D", "A voice is a line in time"),
    "bearing": ("3D", "A call comes from somewhere on the whole sky, not from a compass"),
    "world": ("3D", "A globe to look round: the far side and the edge of night belong to the question"),
    "find": ("2D", "It compares what was found with what is known"),
    "doors": ("2D", "One deck at a time, like the wall maps. Stacked decks would hide each other"),
    "heart": ("2D", "A line in time and a level"),
    "air": ("2D", "One ring, read in passing on a wrist"),
    "chart": ("3D", "The stars lie at different heights, and flat a far one can look like a neighbor. The flat picture is for walls and paper"),
    "duties": ("2D", "A few words in a list"),
    "watches": ("2D", "A table: places down, watches across"),
    "rest": ("2D", "Two switches and a level, read with half an eye from a pillow"),
    "room": ("2D", "Three levels against what people need"),
    "mission": ("2D", "A few steps in their order"),
    "cells": ("2D", "One box for each cell, side by side"),
    "weapons": ("2D", "Rows of places, of which one is empty"),
    "record": ("2D", "A short list that two people agree on"),
    "cell_call": ("2D", "A finger lies on it"),
    "body": ("2D", "A front view, as the doctor stands before the patient"),
    "ward": ("2D", "One floor, like the wall maps"),
    "station_board": ("2D", "A list, read while walking past"),
    "station_clinic": ("2D", "Words"),
    "station_security": ("2D", "One deck from above, like the wall maps"),
    "station_calls": ("2D", "A list"),
    "station_shop": ("2D", "One word"),
    "station_register": ("2D", "A few words, read by two people side by side"),
    "ship_map": ("2D", "One deck from above"),
    "sliders": ("2D", "A finger lies on it"),
    "door": ("2D", "A finger lies on it"),
}
DRAW = {            # how an engine puts a picture on a pane (tools/glass.py makes the panes)
    "2D": "Draw the picture flat on the pane, over TEXCOORD_1. It glows, and the pane itself is black.",
    "3D": "The pane is a window into a small dark box behind it, as wide and high as the pane and `depth.behind` times its height deep. Draw the real models in there, in the colors of `look`, with the player's own camera, so that near things move "
          "against far ones when the head moves. Draw only where the pane is visible: what stands in front of the pane hides the picture, and everything behind the pane (the console's inside, wires, the wall) is ignored, so clear the depth there first "
          "(a stencil, or a second camera that draws into a texture). The lamps of the room don't light it. Keep the whole thing inside the box, with its middle half way back, and nothing in front of the pane. "
          "Where `depth.above_m` is there, the pane lies flat and the picture stands above it instead, up to that height in meters: draw it in the room, and let people and things hide it as they would hide a real one. "
          "Far away, or when nobody looks at it, show the flat picture.",
}
DEPTH = {"chart": dict(behind=0, above_m=1.2)}  # all others in 3D: one pane's height deep


def glass(id, name, asks, where, w=W, h=H):
    def keep(f):
        MADE[id] = (f, name, asks, where, w, h)
        return f
    return keep


@glass("flight", "Flight", "Where does the ship really go, and when must I brake?", "helm, in the middle")
def _(g):
    x, y, w, h = 840, 310, 760, 250              # the view ahead: 90 degrees to either side, 30 up and down
    g.path(f"M{x - w + 60} {y - h}H{x + w - 60}Q{x + w} {y - h} {x + w} {y - h + 60}V{y + h - 60}Q{x + w} {y + h} {x + w - 60} {y + h}H{x - w + 60}Q{x - w} {y + h} {x - w} {y + h - 60}V{y - h + 60}Q{x - w} {y - h} {x - w + 60} {y - h}z", "dim", 5)
    for k in (-2, -1, 1, 2):                     # every 30 degrees
        g.line(x + k * w / 3, y - 34, x + k * w / 3, y + 34, "dim", 5)
    with g.part("nose", "where the bow points", "stands still: it is the ship"):
        g.path(f"M{x - 130} {y}H{x - 46}M{x + 46} {y}H{x + 130}M{x} {y + 46}V{y + 100}", "ink", 15)
    with g.part("drift", "the direction that the ship really moves in, on the view ahead", "goes to that side and height; the edges are 90 degrees to the side and 30 up and down, and it waits at the edge when it is farther off"):
        g.line(x + 46, y - 20, x + 262, y - 116, "line", 7, "4 18")
        g.circle(x + 316, y - 140, 52, "look", 15)
    x0, x1, yy = 90, 1590, 690
    g.line(x0, yy, x1, yy, "deep", 44)
    with g.part("way", "the distance to where we are going", "shrinks from the right until it is gone"):
        g.line(x0, yy, 1190, yy, "ink", 44)
    with g.part("brake", "the distance needed to stop", "stands where braking must begin; lights up when the way reaches it"):
        g.path(f"M560 {yy - 62}V{yy + 62}", "look", 18)


@glass("around", "Around us", "Who is near, and whose weapons reach whom?", "tactical, and a shuttlecraft's second glass")
def _(g):
    x, y, far = 840, 430, 610                    # seen at a slant from behind and above, bow away from us
    g.ring(x, y, far, "dim", 5)
    with g.part("our_reach", "how far our beams reach", "its radius"):
        g.ring(x, y, 360, "line", 10)
    g.ship(x, y, .74, flat=.62)
    with g.part("contact_1", "another ship: a diamond for an enemy, a circle for a friend, a square for anybody else", "sits over the place where the ship is; the stem is how far above or below us, the dashed ring how far its weapons reach"):
        g.ring(x + 330, y - 110, 250, "act", 8, dash="20 16")
        g.line(x + 330, y - 110, x + 330, y - 262, "act", 8)
        g.path(f"M{x + 330} {y - 372}l56 56l-56 56l-56 -56z", "act", 0, "act")
    with g.part("contact_2", "another ship", "as contact_1"):
        g.line(x - 420, y + 60, x - 420, y + 190, "line", 8)
        g.circle(x - 420, y + 212, 42, "line", 0, "line")
        g.ring(x - 420, y + 60, 26, "line", 6)


@glass("course", "Course", "Where are we going?", "helm, beside the throttle")
def _(g):
    x, y = 760, 400
    g.circle(x, y, 56, "look", 0, "look")
    for r in (270, 470, 690):
        g.put(f'<ellipse cx="{x}" cy="{y}" rx="{r}" ry="{r * .48:.0f}" fill="none" stroke="{g.c["dim"]}" stroke-width="5"/>')
    for r, a in ((270, 200), (470, 130)):
        g.circle(x + r * math.cos(math.radians(a)), y + r * .48 * math.sin(math.radians(a)), 26, "line", 0, "line")
    with g.part("course", "the way to the goal", "its start follows the ship"):
        g.path("M210 690C560 800 1000 640 1142 236", "ink", 12, dash="4 26")
        g.path("M210 622l38 98l-38 -22l-38 22z", "ink", 0, "ink")
    with g.part("goal", "where we are going", "its place and its name"):
        g.circle(1160, 180, 54, "look", 14)
        g.text(1242, 160, "Near", 88, at="start")
        g.text(1242, 258, "Shelter", 88, at="start")


@glass("docking", "Docking", "Are the two collars in line?", "helm, beside the stick")
def _(g):
    x, y = 840, 400
    g.circle(x, y, 340, "dim", 6)
    g.circle(x, y, 236, "ink", 14)
    for i in range(12):
        a = math.radians(15 + 30 * i)
        g.circle(x + 288 * math.cos(a), y + 288 * math.sin(a), 11, "line", 0, "line")
    with g.part("our_collar", "our own collar, as the camera in our port sees it", "slides and turns; lies on the other one when we are in line, and turns white"):
        g.circle(x + 74, y - 46, 236, "look", 14)
        g.path(f"M{x + 74} {y - 312}l30 -50h-60z", "look", 0, "look")
    with g.part("nearer", "how far the collars are apart", "both bars grow toward the middle and meet at contact"):
        g.line(90, y, 400, y, "line", 34)
        g.line(1590, y, 1280, y, "line", 34)


@glass("ship", "Our ship", "Where are we hurt?", "engineering, operations and the captain's seat")
def _(g):
    x, y, k = 840, 400, 5.15                     # lying, bow to the right, so that she is as large as the glass allows
    with g.part("areas", "the ship, in the areas that can be hurt: sphere (homes and bridge), petals, tanks, engines, coil", "the group of an area turns amber when it is hurt and orange when it is lost; petals close round the sphere when the real ones do"):
        g.put(f'<g transform="translate({x} {y}) rotate(90) scale({k})" stroke="{g.c["line"]}" stroke-width="1.3" stroke-linejoin="round" fill="{g.c["deep"]}">')
        for area, d in OURS.items():
            g.put(f'<path id="{area}" d="{d}"' + (' stroke="none" fill="' + g.c["dim"] + '"' if area == "coil" else "") + "/>")
        g.put("</g>")
    with g.part("hurt", "where exactly it was hit", "lies over that place on the ship"):
        g.put(f'<path transform="translate({x} {y}) rotate(90) scale({k})" d="M3 -26.5H24Q27.5 -26.5 27.5 -23V1Q27.5 4.5 24 4.5H3z" fill="{g.c["look"]}"/>')
    with g.part("team", "where a repair team works", "stands at that part"):
        g.line(x + 57, y + 156, x + 57, y + 226, "ink", 9)
        g.circle(x + 57, y + 268, 40, "ink", 14)


@glass("shields", "Shields", "Which side is open?", "tactical")
def _(g):
    x, y = 840, 410                              # seen from behind and above, as in `around`
    g.ship(x, y, 1.15, flat=.62)
    for i, (n, q) in enumerate((("bow", 3), ("starboard", 1), ("stern", 3), ("port", 3))):
        with g.part("shield_" + n, f"how strong the shield is at the {n}", "three arcs when full, none when it is open"):
            for k in range(3):
                g.ring(x, y, 470 + 118 * k, ("look" if q == 1 else "ink") if k < q else "deep", 30, 90 * i - 38, 90 * i + 38)


@glass("target", "Their ship", "Where are they weak?", "tactical")
def _(g):
    x, y = 840, 400                              # lying, bow to the right, like our own ship on `ship`
    g.path(f"M{x + 560} {y}l-200 190h-560l-210 -96v-188l210 -96h560z", "act", 10, "deep")
    g.path(f"M{x + 100} {y - 190}v380M{x - 200} {y - 190}v380", "dim", 6)
    for s, q in ((-1, 3), (1, 1)):
        with g.part("their_shield_" + ("port" if s < 0 else "starboard"), "how strong their shield is on that side", "three bars when full, none when it is open"):
            for k in range(3):
                g.path(f"M{x - 420 + 40 * k} {y + s * (238 + 50 * k)}H{x + 420 - 40 * k}", "act" if k < q else "deep", 24)
    with g.part("aim", "the part that we aim at", "frames that part"):
        g.path(f"M{x - 212} {y - 178}l-186 84v188l186 84z", "look", 0, "look")
        g.path(f"M{x - 440} {y - 110}v-100h100M{x - 440} {y + 110}v100h100M{x - 160} {y - 110}v-100h-100M{x - 160} {y + 110}v100h-100", "ink", 16)


@glass("jump", "Jump drive", "Can we leave yet?", "helm and engineering, while the drive charges")
def _(g):
    x, y = 840, 400
    g.circle(x, y, 315, "deep", 60)
    with g.part("charge", "how far the jump drive is charged", "the ring closes, and then turns white"):
        g.arc(x, y, 315, 0, 252, "line", 60)
    g.ship(x, y, 1.75)


@glass("drive", "Drive", "Is the drive well?", "engineering and the engine room")
def _(g):
    for i, q in enumerate((.72, .74, .70, .95, .73, .71)):
        x = 260 + 232 * i
        g.path(f"M{x} 130V670", "deep", 130)
        with g.part(f"coil_{i + 1}", f"how hot field coil {i + 1} is", "its height; amber above the mark"):
            g.path(f"M{x} {670 - 540 * q:.0f}V670", "look" if q > .85 else "line", 130)
    g.line(130, 168, 1550, 168, "ink", 9, "4 22")


@glass("power", "Power", "Where does the power go?", "engineering and operations")
def _(g):
    for i, (n, q) in enumerate((("Shields", 1.0), ("Weapons", .55), ("Engines", .5), ("Ship", .35))):
        y = 115 + 190 * i
        g.text(104, y + 30, n, 86, at="start")
        g.line(590, y, 1560, y, "deep", 84)
        with g.part("power_" + n.lower(), f"how much power goes to: {n.lower()}", "its length"):
            g.line(590, y, 590 + 970 * q, y, "ink" if i == 0 else "line", 84)


@glass("signal", "Signal", "Is somebody calling?", "communications")
def _(g):
    pts = [(80 + 9.5 * i, 400 - 345 * math.exp(-((i - 82) / 46) ** 2) * math.sin(i * .62)) for i in range(160)]
    g.line(80, 400, 1600, 400, "deep", 8)
    with g.part("wave", "the signal that comes in", "moves with the voice; flat when nobody calls"):
        g.path("M" + "L".join(f"{a:.0f} {b:.0f}" for a, b in pts), "ink", 14)


@glass("bearing", "Bearing", "Where does the call come from?", "communications and sciences")
def _(g):
    x, y = 840, 400                              # seen from behind and above, as in `around`
    g.ring(x, y, 740, "dim", 6)
    g.ship(x, y, .95, flat=.62)
    with g.part("caller", "where the caller is", "turns round the ship, and climbs or sinks when the caller is above or below"):
        for r in (330, 460, 590):
            g.ring(x, y, r, "look", 32, 32, 74)


@glass("world", "World", "Where could we go down?", "sciences")
def _(g):
    x, y, r = 840, 400, 350
    g.circle(x, y, r, "line", 9, "deep")
    g.path(f"M{x - 273} {y - 217}C{x - 131} {y - 164} {x - 175} {y - 22} {x - 44} {y - 33}S{x + 66} {y + 175} {x - 33} {y + 346}A350 350 0 0 1 {x - 273} {y - 217}z", "dim", 0, "dim")
    with g.part("place_1", "a place where a shuttlecraft can land", "lies on the ground there; the chosen one is ringed"):
        g.circle(x + 130, y - 100, 26, "ink", 0, "ink")
        g.circle(x + 130, y - 100, 64, "ink", 13)
    with g.part("place_2", "another such place", "as place_1"):
        g.circle(x - 100, y + 120, 28, "look", 0, "look")
    with g.part("orbit", "where the ship is", "goes round"):
        g.put(f'<ellipse cx="{x}" cy="{y}" rx="700" ry="150" transform="rotate(-14 {x} {y})" fill="none" stroke="{g.c["line"]}" stroke-width="8" stroke-dasharray="4 24"/>')
        g.path(f"M{x + 680} {y - 222}l38 92l-38 -20l-38 20z", "ink", 0, "ink")


@glass("find", "What the scan found", "Is there anything there?", "sciences, the hand scanner, and the bench for samples in the medical bay")
def _(g):
    x, y = 840, 400
    for i in range(5):
        g.circle(x, y, 75 + 70 * i, "dim", 5)
    with g.part("trace", "something that is not rock or ice", "shows where it is; grows as the scanner comes nearer"):
        g.circle(x + 168, y - 124, 100, "look", 0, "look", op=.25)
        g.circle(x + 168, y - 124, 54, "look", 0, "look")
    g.path(f"M{x} {y - 34}v68M{x - 34} {y}h68", "ink", 14)


@glass("doors", "Aboard", "Is everybody where they should be?", "operations, communications and the security room")
def _(g):
    for d in range(4):
        y = 130 + 180 * d
        x0, x1 = 90 + 90 * abs(1.4 - d), 1590 - 90 * abs(1.4 - d)
        n = 7 - (d in (0, 3))
        for i in range(n):
            a, w = x0 + (x1 - x0) * i / n, (x1 - x0) / n - 18
            hot = (d, i) == (2, 4)
            if hot:
                with g.part("call", "a room that needs somebody", "lights that room"):
                    g.path(f"M{a + 9} {y - 62}h{w}v124h{-w}z", "look", 0, "look")
            else:
                g.path(f"M{a + 9:.0f} {y - 62}h{w:.0f}v124h{-w:.0f}z", "dim", 5, "deep")


@glass("heart", "Patient", "Will they live?", "at the head and the foot of every bed in the medical bay")
def _(g):
    with g.part("beat", "the patient's heart", "runs to the left with each beat; slows, and stops"):
        g.path("M90 420H420l46 -44l44 44h60l40 60l66 -330l72 420l52 -190l40 40h110l46 -44l44 44h420", "ink", 14)
    with g.part("blood", "how much blood is left", "changes with what the player does, and stands still while they think; the mark is where the patient dies"):
        g.line(90, 690, 1590, 690, "deep", 34)
        g.line(90, 690, 1010, 690, "look", 34)
    g.line(440, 645, 440, 735, "act", 14)


# ---------------------------------------------------------------- where people live. No hour stands in these: a game writes it into `wake`, if its story needs one
@glass("duties", "Duties", "What is still to be done?", "the desk of an officer, and a wall in the quarters", W, 720)
def _(g):
    for i, (t, c) in enumerate((("Hull survey, deck 2", "look"), ("Pressure drill, deck 3", "line"), ("Look in at the medical bay", "line"), ("Count the spare suits", "dim"))):
        y = 105 + 170 * i
        with g.part(f"duty_{i + 1}", "one duty" + (", the most urgent first" if i == 0 else ""), "its words; amber when somebody waits for it, dim with a tick when it is done"):
            g.circle(140, y, 42, c, 12, "look" if i == 0 else None)
            if c == "dim":
                g.path(f"M118 {y + 2}l16 18l30 -38", "dim", 12)
            g.text(240, y + 34, t, 98, {"look": "look", "line": "ink", "dim": "dim"}[c], "start")
        if i < 3:
            g.line(240, y + 85, 1580, y + 85, "deep", 6)


@glass("watches", "Watches", "Who is on watch?", "a wall in the quarters, the briefing room and the security room")
def _(g):
    person = lambda x, y, c: (g.circle(x, y - 30, 18, c, 0, c), g.path(f"M{x - 32} {y + 40}v-18a32 30 0 0 1 64 0v18z", c, 0, c))     # noqa: E731
    with g.part("now", "the watch that is on duty", "stands over the first, second or third watch"):
        g.put(f'<rect x="1005" y="45" width="270" height="710" rx="40" fill="{g.c["dim"]}" fill-opacity=".55"/>')
    for i, (n, many) in enumerate((("Bridge", (2, 3, 2)), ("Engine room", (2, 2, 2)), ("Medical bay", (1, 2, 1)), ("Security", (1, 1, 1)))):
        y = 130 + 180 * i
        with g.part(f"place_{i + 1}", "how many are on watch there, in each of the three watches", "one person more or fewer; a name when the game wants one"):
            g.text(95, y + 30, n, 86, at="start")
            for j, k in enumerate(many):
                for q in range(k):
                    person(840 + 300 * j + 76 * (q - (k - 1) / 2), y, "ink" if j == 1 else "line")
        if i < 3:
            g.line(95, y + 90, 1585, y + 90, "deep", 6)


@glass("rest", "Rest", "May anybody wake me?", "the wall beside a bed", 940, 800)
def _(g):
    with g.part("quiet", "whether calls come through: nobody, or only what can't wait", "the moon is full for nobody, a crescent for what can't wait"):
        g.path("M395 70A150 150 0 1 0 545 290A125 125 0 0 1 395 70z", "ink", 0, "ink")
        g.text(470, 480, "Urgent calls only", 84)
    with g.part("wake", "the hour to get up", "a bell until a game writes the hour here; dim when none is set"):
        g.path("M640 250q0 -70 60 -74q60 4 60 74v34l18 28h-156l18 -28zM680 334q20 18 40 0", "dim", 12)
    g.path("M130 642a46 46 0 1 0 .1 0", "line", 11)
    for k in range(8):
        a = math.radians(45 * k)
        g.line(130 + 62 * math.cos(a), 688 + 62 * math.sin(a), 130 + 82 * math.cos(a), 688 + 82 * math.sin(a), "line", 11)
    g.line(270, 688, 840, 688, "deep", 34)
    with g.part("lamp", "how bright the lamp over the bed is", "the handle slides from left to right"):
        g.line(270, 688, 490, 688, "line", 34)
        g.line(490, 654, 490, 722, "ink", 46)


@glass("room", "This room", "Is the air good in here?", "beside doors and on the walls of every room, and beside the visitors' bed", 1000, 800)
def _(g):
    for i, (id, n, q, least) in enumerate((("air", "Air", .86, .62), ("pressure", "Pressure", .90, .70), ("warmth", "Warmth", .58, .30))):
        y = 150 + 250 * i
        g.text(100, y, n, 96, at="start")
        g.line(118, y + 74, 882, y + 74, "deep", 60)
        with g.part(id, n.lower() + " in this room", "its length; orange below the mark"):
            g.line(118, y + 74, 118 + 764 * q, y + 74, "line", 60)
        g.line(118 + 764 * least, y + 30, 118 + 764 * least, y + 118, "ink", 10)


@glass("air", "Air", "How far can I go?", "the wrist of a spacesuit")
def _(g):
    x, y = 840, 400
    g.arc(x, y, 290, -135, 135, "deep", 60)
    with g.part("air", "the air that is left", "the ring shortens toward the left with each stretch of the way and each piece of work, never with the clock"):
        g.arc(x, y, 290, -135, 62, "ink", 60)
    with g.part("way_back", "the air needed for the way back", "stands where it is time to turn round"):
        g.line(x - 330, y - 128, x - 212, y - 82, "look", 20)
    g.path(f"M{x - 70} {y - 90}h140v180a24 24 0 0 1 -24 24h-92a24 24 0 0 1 -24 -24zM{x - 30} {y - 90}v-40h60v40", "ink", 12)


@glass("chart", "Star chart", "What lies around us?", "the chart table on the bridge, and the briefing table", 1600, 1600)
def _(g):
    import icons
    sys_ = {e["culture"]: e for e in icons.CATALOG.values() if e["kind"] == "system"}
    at = lambda c: (lambda p: (800 + p[0] * 14.5, 800 - p[1] * 14.5))(sys_[c]["values"]["position_ly"])
    home = at("human")
    for r in (230, 460, 690):
        g.circle(800, 800, r, "deep", 5)
    near = {c: at(c) for c in sys_ if math.dist(at(c), (800, 800)) < 720}
    taken = []
    for c in sorted(near, key=lambda c: (c not in ("human", "hallin"), near[c])):
        x, y = near[c]
        star = c in ("human", "hallin")
        name = sys_[c]["name"]
        w = len(name) * 33 + 20
        side = next((s for s in ((-1, 1) if c != "marowen" and x < home[0] and y > home[1] else (1, -1)) if all(not (x + (26 if s > 0 else -26 - w) < q[2] and q[0] < x + (26 + w if s > 0 else -26) and abs(y - q[1]) < 62) for q in taken) and 800 - math.sqrt(max(0, 780 ** 2 - (y - 800) ** 2)) < x + s * (26 + w) < 800 + math.sqrt(max(0, 780 ** 2 - (y - 800) ** 2))), None)
        with g.part("star_" + c, "the home system of: " + c, "its real place in light-years"):
            g.circle(x, y, 22 if star else 15, "ink" if star else "line", 0, "ink" if star else "line")
            if side:
                g.text(x + side * (62 if c == "hallin" else 34), y + 20, name, 60, "ink" if star else "line", "start" if side > 0 else "end", star)
                taken.append((x + (26 if side > 0 else -26 - w), y, x + (26 + w if side > 0 else -26)))
    x, y = near["hallin"]
    with g.part("course", "the course that is set", "from the ship to the goal"):
        g.line(*home, x, y, "look", 11)
        g.circle(x, y, 44, "look", 10)


# ---------------------------------------------------------------- touch panels: what a finger does at each desk, four large keys and no more
KEYS = {        # desk: (where, [(id of the key, its sign, what it does)]). A sign is group/id of ui/icons, or drawn here in its 24 units
    "helm": ("helm", (("dock", "actions/dock", "dock there"), ("course", "map/course", "follow the course that is set"), ("jump", "actions/jump", "jump"), ("hold", "actions/wait", "stop here and hold still"))),
    "operations": ("operations", (("repair", "actions/repair", "send a repair team to what is lit"), ("power", "actions/power", "move power to what is lit"), ("doors", "menu/lock", "close the pressure doors"), ("lifeboats", "systems/lifeboat", "make the lifeboats ready"))),
    "sciences": ("sciences", (("scan", "actions/scan", "scan what is ahead"), ("compare", "actions/study", "compare it with what is known"), ("land", "actions/land", "look for a place to land"), ("mark", "actions/mark", "show it to everybody on the bridge"))),
    "communications": ("communications", (("call", "actions/hail", "call them, or answer"), ("translate", "menu/language", "translate"), ("whole_ship", "status/speaking", "speak to the whole ship"), ("end", "dialogue/end_call", "end the call"))),
    "tactical": ("tactical", (("shields", "systems/shield", "raise the shields"), ("next", "actions/next_target", "aim at the next one"), ("fire", "actions/attack", "fire"), ("hold_fire", "actions/hold_fire", "hold fire"))),
    "engineering": ("engineering", (("cool", "dangers/cold_chain", "cool the drive"), ("charge", "status/charging", "charge the jump drive"), ("repair", "actions/repair", "send a repair team to what is lit"), ("stop", "status/disabled", "shut the drive down"))),
    "bed": ("beside a bed in the medical bay", (("head", "M3 5L10 14H21|M12 14V20|M7 20H17", "raise the head of the bed, and lower it again"), ("knees", "M3 14H9L14 8L21 14|M12 15V20|M7 20H17", "raise the knees, and lower them again"), ("warmth", "M7 4Q4 8 7 12T7 20|M12 4Q9 8 12 12T12 20|M17 4Q14 8 17 12T17 20", "warm the bed, or cool it"), ("call", "M5 16A7 7 0 0 1 19 16z|M3 19H21|M12 5V9", "call somebody"))),
    "medical": ("the medics' desk, and the treatment bed", (("scan", "actions/scan", "scan whoever lies on the treatment bed"), ("show", "status/seen", "show the bed that is lit on the large glass"), ("call", "status/speaking", "speak to the bed that is lit"), ("everybody", "menu/alert", "call whoever can help"))),
    "briefing": ("briefing", (("wall", "status/seen", "show on the wall what lies on this glass"), ("table", "map/star", "show it over the table"), ("whole_ship", "status/speaking", "speak to the whole ship"), ("write_down", "goods/documents", "write down what was agreed"))),
    "security": ("security", (("lock", "menu/lock", "lock the cell that is lit"), ("open", "menu/unlock", "open it"), ("call", "actions/hail", "speak to whoever is in it"), ("everybody", "menu/alert", "call the whole watch"))),
    "ship": ("the captain's wing under `ship`", (("stations", "menu/alert", "everybody to their stations"), ("whole_ship", "status/speaking", "speak to the whole ship"), ("petals", "d 12 10 4|M7 21C1 17 1 8 6 3M17 21C23 17 23 8 18 3|M12 17V22", "close the petals over the sphere, or open them"), ("repair", "actions/repair", "send a repair team to what is lit"))),
    "contact": ("the captain's wing under `around`", (("call", "actions/hail", "call the ship that is lit"), ("shields", "systems/shield", "raise the shields"), ("shuttle", "kinds/shuttlecraft", "send the shuttlecraft"), ("hold_fire", "actions/hold_fire", "hold fire"))),
}


def key(g, x, y, w, h, sign, size, lit=False):
    """A large key with its sign in the middle."""
    g.put(f'<rect x="{x:.0f}" y="{y:.0f}" width="{w:.0f}" height="{h:.0f}" rx="40" fill="{g.c["dim" if lit else "deep"]}" fill-opacity="{1 if lit else .62}"/>')
    g.put(f'<g color="{g.c["ink" if lit else "line"]}" transform="translate({x + w / 2 - size / 2:.0f} {y + h / 2 - size / 2:.0f}) scale({size / 24:.3f})">{sign}</g>')


def touch(desk, where, signs):
    def draw_(g):
        import icons
        for i, (id, sign, does) in enumerate(signs):
            if "|" not in sign:
                group, icon = sign.split("/")
                sign = icons.ICONS[group][icon][1]
            with g.part(id, does, "lights up while it is under way"):
                key(g, 40 + 450 * (i % 2), 40 + 370 * (i // 2), 430, 350, icons.draw(sign), 230)
    FORMAT["keys_" + desk] = "2D", "A finger lies on it"
    glass("keys_" + desk, f"Keys: {where.split(' under')[0]}" + (f", {desk}" if "under" in where else ""), "What can I do here?", "the flat of the desk: " + where, 960, 800)(draw_)


for desk_, (where_, signs_) in KEYS.items():
    touch(desk_, where_, signs_)


# half of a person seen from the front, 1 high: across, down from the crown
TRUNK = [(0, .112), (.024, .115), (.026, .143), (.058, .163), (.104, .177), (.121, .196), (.104, .235), (.093, .262), (.087, .33), (.077, .385), (.083, .445), (.096, .50), (.098, .56),
         (.087, .66), (.068, .735), (.069, .80), (.060, .855), (.041, .93), (.046, .965), (.053, .988), (.024, .994), (.021, .93), (.024, .85), (.029, .80), (.022, .735), (.020, .66), (.011, .535), (0, .52)]
ARM = [(.108, .186), (.131, .205), (.140, .235), (.146, .30), (.153, .36), (.163, .43), (.167, .468), (.176, .505), (.172, .548), (.162, .560), (.154, .535), (.151, .50), (.146, .468), (.131, .41), (.121, .36), (.114, .30), (.106, .24)]


@glass("body", "Body", "Where are they hurt?", "over the treatment bed and in the care room of the medical bay")
def _(g):
    x, y, k = 430, 30, 740
    for q in (1, -1):
        g.path(soft([(x + q * k * a, y + k * b) for a, b in ARM]), "line", 7, "deep")
    g.path(soft([(x + k * a, y + k * b) for a, b in TRUNK + [(-a, b) for a, b in TRUNK[:0:-1]]]), "line", 7, "deep")
    g.circle(x, y + k * .063, k * .055, "line", 7, "deep")
    for i, (a, b, t, c) in enumerate(((.085, .215, "Shoulder", "look"), (-.055, .345, "Ribs", "ink"), (.055, .68, "Knee", "ink"))):
        u, v, w = x + k * a, y + k * b, (210, 400, 590)[i]
        with g.part(f"wound_{i + 1}", "one place that is hurt" + (", the most urgent first" if i == 0 else ""), "its place on the body and its word; amber when it can't wait, gone when it is healed"):
            g.path(f"M{u + 30:.0f} {v:.0f}L760 {w}H880", c, 8)
            g.circle(u, v, 30, c, 10)
            g.circle(u, v, 9, c, 0, c)
            g.text(920, w + 34, t, 100, c, "start")


@glass("ward", "Ward", "Who needs hands first?", "the medics' desk and the wall of the medical bay")
def _(g):
    at = lambda x, y: (840 + 54 * x, 400 - 54 * y)     # noqa: E731  as somebody at the desk sees the bay before them: to the right is the side of the four beds
    g.put(f'<rect x="402" y="45" width="876" height="710" rx="150" fill="{g.c["back"]}" stroke="{g.c["line"]}" stroke-width="10"/>')
    x, y = at(-3.15, -1.35)
    g.path(f"M{x:.0f} {y + 90:.0f}V{y + 60:.0f}Q{x:.0f} {y:.0f} {x - 60:.0f} {y:.0f}H410M{x:.0f} {y + 160:.0f}V750", "dim", 8)
    g.path("M770 300A78 78 0 0 0 910 300", "dim", 14)
    beds = [(6.62, -4.05), (6.62, -1.62), (6.62, .78), (6.62, 3.25), (-6.62, 1.05), (-6.62, 3.35), (-5.75, -4.15), (-.55, -3.35), (3.35, -4.75)]
    for i, (x, y) in enumerate(beds):
        u, v = at(x, y)
        w, h = (112, 62) if i < 6 else (62, 112) if i < 8 else (130, 100)
        used, hot = i in (1, 3, 4, 6), i == 3
        id, what = (f"bed_{i + 1:02d}", f"the bed at Bed_{i + 1:02d}") if i < 7 else (("bed_treatment", "the treatment bed"), ("bed_visitor", "the visitors' bed"))[i - 7]
        with g.part(id, what, "empty, or with a dot for whoever lies there; amber for the one who needs hands first"):
            g.put(f'<rect x="{u - w / 2:.0f}" y="{v - h / 2:.0f}" width="{w}" height="{h}" rx="18" fill="{g.c["look" if hot else "dim" if used else "deep"]}" stroke="{g.c["look" if hot else "line" if used else "dim"]}" stroke-width="7"/>')
            if used:
                g.circle(u, v, 17, "ink", 0, "back" if hot else "ink")


# ---------------------------------------------------------------- the briefing room and the security room
@glass("mission", "Mission", "What are we going to do, and in which order?", "the wall of the briefing room, and the places at its table")
def _(g):
    steps = (("Fly there", "ink"), ("Find a way in", "look"), ("Bring them out", "line"), ("Everybody home", "line"))
    g.path("M200 175V625", "deep", 16)
    for i, (t, c) in enumerate(steps):
        y = 130 + 180 * i
        with g.part(f"step_{i + 1}", "one step of the plan", "its words; filled with a tick when it is done, amber while it is under way"):
            g.circle(200, y, 52, "line" if c != "look" else "look", 12, "line" if i == 0 else "look" if i == 1 else "back")
            if i == 0:
                g.path(f"M174 {y + 2}l18 20l34 -44", "back", 14)
            g.text(320, y + 34, t, 100, c if c == "look" else "ink", "start")
    with g.part("goal", "where it happens", "the world, station or ship that the plan is about"):
        g.circle(1400, 250, 150, "line", 8, "deep")
        g.path("M1260 200Q1400 150 1540 200M1252 275Q1400 235 1548 275M1285 348Q1400 318 1515 348", "dim", 8)
    with g.part("way", "how far we have come", "the ship moves along the line to the goal"):
        g.path("M1290 520Q1290 460 1318 405", "look", 12, None, "4 30")
        g.ship(1290, 640, .9)


@glass("cells", "Cells", "Who is held, and are they well?", "the desk of the security room")
def _(g):
    for i, held in enumerate((True, False)):
        x = 110 + 760 * i
        with g.part(f"cell_{i + 1}", "one cell", "somebody stands in it while it is used, and its door is closed; an empty one stands open"):
            g.path(f"M{x + 430} 540H{x}V80H{x + 700}V540H{x + 650}", "line" if held else "dim", 12)
            g.line(x + 430, 540, x + 650, 540, "look", 26) if held else g.line(x + 430, 540, x + 430, 330, "dim", 26)
            g.path(f"M{x + 60} 190h250v80h-250z", "dim", 8, "deep")
            g.text(x + 350, 680, "Held" if held else "Free", 96, "look" if held else "line")
        if held:
            g.circle(x + 450, 250, 42, "ink", 0, "ink")
            g.path(f"M{x + 370} 450v-60a80 74 0 0 1 160 0v60z", "ink", 0, "ink")


@glass("weapons", "Weapons", "Is every weapon in its place?", "the desk of the security room")
def _(g):
    for i, (n, have, all_) in enumerate((("Rifles", 9, 10), ("Stun staves", 8, 8), ("Charges", 7, 8))):
        y = 160 + 240 * i
        g.text(95, y + 34, n, 96, at="start")
        with g.part(("rifles", "staves", "charges")[i], n.lower() + " in the cabinet", "one light for each place; a hollow one is out, and somebody has signed for it"):
            for k in range(all_):
                x, out = 720 + 84 * k, k >= have
                g.path(f"M{x} {y - 66}h52v132h-52z", "look" if out else "line", 9 if out else 0, None if out else "line")
        if i < 2:
            g.line(95, y + 120, 1585, y + 120, "deep", 6)


@glass("record", "Record", "What was found, and do both agree?", "the post beside the search frame of the security room, with one side for each of the two")
def _(g):
    g.circle(290, 130, 58, "line", 0, "line")
    g.path("M290 250V440", "line", 120)
    g.path("M200 235L165 450M380 235L415 450", "line", 44)
    g.path("M256 460V705M324 460V705", "line", 54)
    for i, (id, t, c) in enumerate((("name", "Name", "ink"), ("search", "Search", "ink"), ("belongings", "Belongings", "look"), ("agreed", "Read and agreed", "dim"))):
        y = 130 + 180 * i
        with g.part(id, t.lower(), "a tick when it is done; amber while it is under way, dim before"):
            g.circle(660, y, 44, {"ink": "line"}.get(c, c), 12, "look" if c == "look" else None)
            if c == "ink":
                g.path(f"M638 {y + 2}l16 18l30 -38", "line", 12)
            g.text(760, y + 34, t, 96, c, "start")


@glass("cell_call", "Call somebody", "Who comes if I call?", "the wall inside a cell", 1024, 800)
def _(g):
    import icons
    for i, (id, t, sign, does) in enumerate((("help", "Help", icons.ICONS["menu"]["alert"][1], "call the watch"), ("doctor", "Doctor", icons.ICONS["systems"]["medical"][1], "call a doctor"), ("counsel", "Counsel", icons.ICONS["dialogue"]["listen"][1], "call whoever speaks for me"))):
        y = 36 + 249 * i
        with g.part(id, does, "lights up until somebody has answered"):
            key(g, 36, y, 952, 230, "", 1)
            g.put(f'<g color="{g.c["ink"]}" transform="translate(96 {y + 35}) scale({160 / 24:.3f})">{icons.draw(sign)}</g>')
            g.text(320, y + 152, t, 110, at="start")


# ---------------------------------------------------------------- a space station. These show no name, no ship and no hour: a game writes them
@glass("station_board", "Ships", "Which ship is where, and who is still awaited?", "the board on the promenade of Open Door, on both its sides", 2156, 800)
def _(g):
    X = (70, 700, 1190, 1730)
    for x, t in zip(X, ("Ship", "Place", "From or to", "State")):
        g.text(x, 74, t, 56, "line", "start")
    g.line(60, 104, 2096, 104, "dim", 6)
    for i, place in enumerate(("Berth 1", "Berth 1, above", "Berth 2", "Berth 2, above", "Outer collar", "Cargo bay", "", "")):
        y = 149 + 84 * i
        if place and i % 2:
            g.put(f'<rect x="60" y="{y - 42}" width="2036" height="84" rx="14" fill="{g.c["deep"]}" fill-opacity=".45"/>')
        with g.part(f"row_{i + 1}", "one ship, and where it lies" if place else "a ship that has no place yet", "ship, place, where it comes from or goes to, and its state: here, boarding, due from <place>, overdue, being searched for; amber when somebody waits for news. Never an hour and never a countdown. A missing ship stays until it is known what happened"):
            if place:
                g.text(X[1], y + 21, place, 62, "ink", "start")
                for x, w in zip((X[0], X[2], X[3]), (430, 300, 220)):
                    g.line(x + 6, y, x + w, y, "dim", 8)


@glass("station_clinic", "Clinic", "Where do I go, and may I wait?", "the wall before the clinic of a station", 1464, 800)
def _(g):
    with g.part("next", "who goes in next", "a name instead of these words when somebody is called"):
        g.text(732, 190, "Please wait here", 150)
        g.text(732, 340, "You are called by name", 92, "line")
    with g.part("urgent", "what to do when it can't wait", "stands still; lights up while somebody is carried in"):
        g.put(f'<rect x="130" y="470" width="1204" height="260" rx="44" fill="{g.c["act"]}"/>')
        g.text(732, 585, "Can't wait?", 100, "back")
        g.text(732, 690, "Walk straight in", 100, "back")


@glass("station_security", "Promenade", "What is closed, and where is something wrong?", "the left glass of the security post on a station", 1464, 800)
def _(g):
    x, y, r_ = 420, 400, 270
    for k in range(6):
        with g.part(f"part_{k + 1}", "one of the six parts of the ring, clockwise from the bow", "amber when something is wrong there, dim while it is closed off"):
            p = lambda a, q: f"{x + (r_ + q) * math.sin(math.radians(60 * k + a)):.1f} {y - (r_ + q) * math.cos(math.radians(60 * k + a)):.1f}"     # noqa: B023,E731
            g.path(f"M{p(-26, 48)}A{r_ + 48} {r_ + 48} 0 0 1 {p(26, 48)}L{p(26, -48)}A{r_ - 48} {r_ - 48} 0 0 0 {p(-26, -48)}z", "line", 0, "line")
    for k in range(6):
        with g.part(f"bulkhead_{k + 1}", "the bulkhead between two parts", "a bar across the ring when it is shut, two dots while it is open"):
            for q in (-62, 62):
                g.circle(x + (r_ + q) * math.sin(math.radians(60 * k + 30)), y - (r_ + q) * math.cos(math.radians(60 * k + 30)), 13, "ink", 0, "ink")
    g.circle(x, y, 118, "dim", 8)
    for i, (id, t) in enumerate((("air", "Air"), ("doors", "Doors"), ("bulkheads", "Bulkheads"), ("shutters", "Shutters"))):
        q = 130 + 180 * i
        with g.part(id, t.lower() + " on this deck", "a tick when all is well; amber without one when it is not"):
            g.circle(880, q, 44, "line", 12)
            g.path(f"M858 {q + 2}l16 18l30 -38", "line", 12)
            g.text(970, q + 31, t, 90, "ink", "start")


@glass("station_calls", "Calls", "Who needs us?", "the right glass of the security post on a station", 1464, 800)
def _(g):
    for i in range(4):
        y = 40 + 184 * i
        with g.part(f"call_{i + 1}", "one call for help" + (", the most urgent first" if i == 0 else ""), "the place and what is wrong, in a few words; amber until somebody is on the way, gone when it is over"):
            g.put(f'<rect x="60" y="{y}" width="1344" height="166" rx="34" fill="{g.c["deep"]}" fill-opacity=".55" stroke="{g.c["dim"]}" stroke-width="6"/>')
            g.circle(160, y + 83, 36, "dim", 10)
            g.line(250, y + 83, 250 + (620, 480, 560, 400)[i], y + 83, "dim", 12)


@glass("station_shop", "Shop", "Is anybody here?", "the counter of each shop on a station", 1464, 800)
def _(g):
    with g.part("state", "whether the shop is open", "Open, Back soon or Closed; or what the keeper wants to say, in two words"):
        g.text(732, 510, "Open", 380)


@glass("station_register", "Register of the Missing", "Whom are you looking for?", "the tilted pane on the table in the Register of the Missing, where an officer and whoever asks sit side by side", 1616, 1000)
def _(g):
    with g.part("question", "what is asked next", "Whom are you looking for? Then, when somebody was chosen, the name in its own script, with the name to read below it"):
        g.text(70, 126, "Whom are you looking for?", 104, "ink", "start")
    for i, (id, word, what, moves) in enumerate((("name", "Name", "the name", "chosen by its first letter, then from a short list that takes the place of the list of peoples; nobody has to type"),
                                                 ("people", "People", "the people", "the name of the people chosen below"),
                                                 ("last_seen", "Last seen", "where the person was last seen", "a place, in a few words"))):
        y = 246 + 108 * i
        g.text(70, y, word, 64, "line", "start", False)
        g.line(440, y + 18, 1546, y + 18, "dim", 6)
        with g.part(id, what, moves):
            pass
    with g.part("answer", "what the register knows", "takes the place of the list of peoples: who asked for the person; Still looking or Found; whether an officer is looking now; and where the card stands on the wall: people, row, place. Never that somebody is dead, never a number of days"):
        pass
    sys.path.append(os.path.join(HERE, "..", "..", "common-resolve"))
    from arrivals_pictures import PEOPLES, own_name
    g.put("<style>" + "".join(f"@font-face{{font-family:S{p};src:url(../fonts/scripts/{p}.ttf)}}" for p in PEOPLES if p != "idrin") + "</style>")
    for i, who in enumerate(PEOPLES):
        x, y = 70 + 373 * (i % 4), 556 + 108 * (i // 4)
        own, common = own_name(who)
        with g.part(f"people_{who}", f"the {common}", "lights up while it is chosen. The stick goes from people to people, or a finger touches one"):
            g.put(f'<rect x="{x}" y="{y}" width="357" height="96" rx="26" fill="{g.c["deep"]}" fill-opacity=".62"/>')
            g.put(f'<text x="{x + 178}" y="{y + 66}" font-size="{min(58, 480 // len(own))}" style="font-family:S{who},W" fill="{g.c["ink"]}" text-anchor="middle">{own if who == "idrin" else own.lower()}</text>')


@glass("ship_map", "You are here", "Where is what I look for?", "the map boards of a station or ship. The picture is the promenade deck of Open Door", 1600, 1000)
def _(g):
    plan = json.load(open(os.path.join(HERE, "..", "..", "floor-plans", "open_door.json"), encoding="utf8"))
    at = lambda p: (545 - 14 * p[0], 500 + 14 * p[1])     # noqa: E731      port is on the left of somebody who faces the bow
    marks = dict(Room_Medical=1, Room_Security=2, Room_Transporter=3, Lift_01=4)
    spots = {}
    for q in sorted(plan["rooms"] + plan["connectors"], key=lambda q: q["id"] != "Room_Promenade"):
        if q.get("deck") == "Deck_03" or q["id"] == "Lift_01":
            P = [at(p) for p in q["outline"]]
            ring = q["id"] == "Room_Promenade"
            g.path("M" + "L".join(f"{a:.0f} {b:.0f}" for a, b in P) + "z", "line" if q["id"] in marks else "dim", 0 if ring else 6, "deep")
            if ring:
                g.circle(*at((0, 0)), 14 * 32.7, "line", 6)
            if q["id"] in marks:
                spots[marks[q["id"]]] = (sum(a for a, _ in P) / len(P), sum(b for _, b in P) / len(P))
    for n, a, d in ((5, -60, 27), (6, 58, 27), (7, -14, 27)):
        spots[n] = at((d * math.sin(math.radians(a)), -d * math.cos(math.radians(a))))
    for n, (a, b) in spots.items():
        g.circle(a, b, 38, "ink", 0, "ink")
        g.text(f"{a:.0f}", f"{b + 20:.0f}", n, 56, "back")
    with g.part("here", "the place where this map hangs", "moves to where the map stands"):
        g.circle(*at((0, 27)), 38, "look", 0, "look")
    for i, t in enumerate(("You are here", "Clinic", "Security", "Transporter", "Lift", "Meals", "Trade", "Provisions")):
        y = 90 + 117 * i
        g.circle(1120, y, 38, "look" if i == 0 else "ink", 0, "look" if i == 0 else "ink")
        if i:
            g.text(1120, y + 20, i, 56, "back")
        g.text(1185, y + 24, t, 64, "look" if i == 0 else "ink", "start")


@glass("sliders", "This desk", "Is it too bright, or too loud?", "the flat of every desk, once", 420, 800)
def _(g):
    signs = ("M-46 -32H46V32H-46zM-10 0H10", "M-20 -40H20L46 6H-46zM-30 24L-36 44M0 24V44M30 24L36 44", "M-46 -16H-26L2 -40V40L-26 16H-46zM20 -24Q36 0 20 24M36 -40Q62 0 36 40")
    for i, (id, what, f) in enumerate((("glass", "how bright the glass is", .72), ("lamp", "how bright the lamp over the desk is", .45), ("voices", "how loud voices from the glass are", .60))):
        x, y0, y1 = 75 + 135 * i, 70, 600
        g.put(f'<g transform="translate({x} 712) scale(.92)">')
        g.path(signs[i], "line", 11, None if i != 2 else "line")
        g.put("</g>")
        g.line(x, y0, x, y1, "deep", 30)
        with g.part(id, what, "the handle slides up and down"):
            y = y1 + (y0 - y1) * f
            g.line(x, y, x, y1, "line", 30)
            g.line(x - 32, y, x + 32, y, "ink", 46)


@glass("door", "Door", "May I go through?", "beside a door, over a real button that opens it without power", 560, 800)
def _(g):
    with g.part("open", "open or close the door", "lit while it can be opened"):
        key(g, 36, 36, 488, 354, "<g transform='translate(-3 -3) scale(1.25)' fill='currentColor'><path d='M8.2 5H11V19H8.2zM13 5H15.8V19H13zM6.2 9V15L2.4 12zM17.8 9V15L21.6 12z'/></g>", 240, True)
    with g.part("lock", "lock it", "lit while it is locked"):
        import icons
        key(g, 36, 410, 488, 354, icons.draw(icons.ICONS["menu"]["lock"][1]), 220)


def main():
    from browser import browser
    who = next((a for a in sys.argv[1:] if not a.startswith("-")), "human")
    os.makedirs(OUT, exist_ok=True)
    info = {}
    with browser() as b:
        for id, (f, name, asks, where, w, h) in MADE.items():
            g = Glass(LOOK[who], w, h)
            f(g)
            path = os.path.join(OUT, id + ".svg")
            open(path, "w", encoding="utf-8", newline="\n").write(g.svg())
            page = b.new_page(viewport=dict(width=w, height=h))
            page.goto(pathlib.Path(path).resolve().as_uri())
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(60)
            page.screenshot(path=path[:-4] + ".png")
            page.close()
            info[id] = dict(name=name, asks=asks, where=where, format=FORMAT[id][0], because=FORMAT[id][1], **({"depth": DEPTH.get(id, dict(behind=1))} if FORMAT[id][0] == "3D" else {}), size=[w, h], parts=g.parts)
    json.dump(dict(about="What each glass in a ship shows. A part is the group with that id in <id>.svg. Redraw it in the engine, or move the groups. A touch panel (keys_<desk>, sliders, door) has one part for each key.", draw=DRAW, look=LOOK, glass=info), open(os.path.join(OUT, "instruments.json"), "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    print("INSTRUMENTS", len(info), "parts", sum(len(i["parts"]) for i in info.values()))


if __name__ == "__main__":
    main()
