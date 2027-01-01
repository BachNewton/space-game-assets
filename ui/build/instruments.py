"""python ui/build/instruments.py [culture] : what the glass in a ship shows, as ui/instruments/<id>.svg and .png, and instruments.json.

These lie on surfaces in the world: consoles, the chart table, a wrist, a hand scanner, a bed. Each answers one question at a glance, from where a person sits.
The colors come from the people who own the ship, the drawing stays the same, so a player can read any helm. A part with an id moves: instruments.json says
what it stands for and how it goes. Everything else stands still. Drawn 1680 x 800, the shape of a console's glass; the chart table is 1600 x 1600.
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

    def ship(self, x, y, k=1.0, fill="ink", c="ink", w=0):
        """Our ship from above, bow up."""
        self.path(f"M{x} {y - 60 * k}C{x + 34 * k} {y - 30 * k} {x + 38 * k} {y + 20 * k} {x + 32 * k} {y + 60 * k}H{x + 16 * k}L{x} {y + 6 * k}L{x - 16 * k} {y + 60 * k}H{x - 32 * k}C{x - 38 * k} {y + 20 * k} {x - 34 * k} {y - 30 * k} {x} {y - 60 * k}z", c, w, fill)

    def svg(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}"><style>@font-face{{font-family:W;font-weight:400;src:url(../fonts/WatchkeeperSans-Regular.ttf)}}@font-face{{font-family:W;font-weight:700;src:url(../fonts/WatchkeeperSans-Bold.ttf)}}text{{font-family:W,sans-serif}}</style>'
                f'<rect width="{self.w}" height="{self.h}" fill="{self.c["back"]}"/>\n' + "\n".join(self.out) + "\n</svg>\n")


FORMAT = {          # 3D where height, the far side or depth is part of the question; otherwise 2D. The reason goes into the JSON
    "flight": ("2D", "Only the direction against the bow counts, and that is flat"),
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
}


def glass(id, name, asks, where, w=W, h=H):
    def keep(f):
        MADE[id] = (f, name, asks, where, w, h)
        return f
    return keep


@glass("flight", "Flight", "Where does the ship really go, and when must I brake?", "helm, in the middle")
def _(g):
    x, y, r = 840, 340, 270
    g.circle(x, y, r, "dim", 5)
    g.circle(x, y, r / 2, "dim", 3)
    with g.part("nose", "where the bow points", "stands still: it is the ship"):
        g.path(f"M{x - 86} {y}H{x - 34}M{x + 34} {y}H{x + 86}M{x} {y + 34}V{y + 70}", "ink", 12)
    with g.part("drift", "the direction that the ship moves in, seen from the bow", "goes from the middle toward that side; the rim is 90 degrees"):
        g.line(x + 30, y - 22, x + 110, y - 82, "line", 6, "4 16")
        g.circle(x + 140, y - 104, 36, "look", 12)
    x0, x1, yy = 220, 1460, 714
    g.line(x0, yy, x1, yy, "dim", 22)
    with g.part("way", "the distance to where we are going", "shrinks from the right until it is gone"):
        g.line(x0, yy, 1210, yy, "ink", 22)
    with g.part("brake", "the distance needed to stop", "stands where braking must begin; lights up when the way reaches it"):
        g.path(f"M620 {yy - 48}V{yy + 48}", "look", 14)


@glass("around", "Around us", "Who is near, and whose weapons reach whom?", "tactical, and a shuttlecraft's second glass")
def _(g):
    x, y = 840, 400
    g.circle(x, y, 360, "dim", 4)
    with g.part("our_reach", "how far our beams reach", "its radius"):
        g.circle(x, y, 215, "line", 8)
    g.ship(x, y, .8)
    with g.part("contact_1", "another ship: a diamond for an enemy, a circle for a friend, a square for anybody else", "sits where the ship is, bow up; a stem shows above or below"):
        g.circle(x + 190, y - 190, 150, "act", 7, dash="18 14")
        g.line(x + 190, y - 190, x + 190, y - 140, "act", 6)
        g.path(f"M{x + 190} {y - 228}l38 38l-38 38l-38 -38z", "act", 0, "act")
    with g.part("contact_2", "another ship", "as contact_1"):
        g.line(x - 210, y + 120, x - 210, y + 170, "line", 6)
        g.circle(x - 210, y + 120, 26, "line", 0, "line")


@glass("course", "Course", "Where are we going?", "helm, beside the throttle")
def _(g):
    x, y = 700, 420
    g.circle(x, y, 44, "look", 0, "look")
    for r in (150, 260, 390):
        g.put(f'<ellipse cx="{x}" cy="{y}" rx="{r * 1.35}" ry="{r * .8}" fill="none" stroke="{g.c["dim"]}" stroke-width="4"/>')
    for r, a in ((150, 200), (260, 130)):
        g.circle(x + r * 1.35 * math.cos(math.radians(a)), y + r * .8 * math.sin(math.radians(a)), 20, "line", 0, "line")
    with g.part("course", "the way to the goal", "its start follows the ship"):
        g.path("M330 660C620 760 1010 640 1180 280", "ink", 9, dash="4 22")
        g.path("M330 612l30 78l-30 -18l-30 18z", "ink", 0, "ink")
    with g.part("goal", "where we are going", "its place and its name"):
        g.circle(1190, 250, 40, "look", 10)
        g.text(1256, 226, "Near", 80, at="start")
        g.text(1256, 312, "Shelter", 80, at="start")


@glass("docking", "Docking", "Are the two collars in line?", "helm, beside the stick")
def _(g):
    x, y = 840, 400
    g.circle(x, y, 300, "dim", 6)
    g.circle(x, y, 210, "ink", 12)
    for i in range(12):
        a = math.radians(15 + 30 * i)
        g.circle(x + 255 * math.cos(a), y + 255 * math.sin(a), 9, "line", 0, "line")
    with g.part("our_collar", "our own collar, as the camera in our port sees it", "slides and turns; lies on the other one when we are in line, and turns white"):
        g.circle(x + 66, y - 44, 210, "look", 12)
        g.path(f"M{x + 66} {y - 282}l26 -44h-52z", "look", 0, "look")
    with g.part("nearer", "how far the collars are apart", "both bars grow toward the middle and meet at contact"):
        g.line(70, y, 300, y, "line", 22)
        g.line(1610, y, 1380, y, "line", 22)


@glass("ship", "Our ship", "Where are we hurt?", "engineering, operations and the captain's seat")
def _(g):
    x, y, k = 840, 405, 5.4
    g.ship(x, y, k, "deep", "line", 7)
    g.path(f"M{x} {y - 250}V{y - 20}M{x - 130} {y - 20}H{x + 130}M{x - 170} {y + 120}H{x - 70}M{x + 70} {y + 120}H{x + 170}", "dim", 5)
    with g.part("hurt", "a damaged part: bow, core, port, starboard or stern", "fills that part; orange when it is lost"):
        g.path(f"M{x + 76} {y + 126}H{x + 184}Q{x + 186} {y + 220} {x + 172} {y + 318}H{x + 88}L{x + 62} {y + 210}z", "look", 0, "look")
    with g.part("team", "where a repair team works", "stands at that part"):
        g.circle(x + 330, y + 190, 30, "ink", 10)
        g.line(x + 200, y + 190, x + 296, y + 190, "ink", 6)


@glass("shields", "Shields", "Which side is open?", "tactical")
def _(g):
    x, y = 840, 400
    g.ship(x, y, 2.3)
    for i, (n, q) in enumerate((("bow", 3), ("starboard", 1), ("stern", 3), ("port", 3))):
        with g.part("shield_" + n, f"how strong the shield is at the {n}", "three arcs when full, none when it is open"):
            for k in range(3):
                g.arc(x, y, 236 + 52 * k, 90 * i - 38, 90 * i + 38, ("look" if q == 1 else "ink") if k < q else "deep", 24)


@glass("target", "Their ship", "Where are they weak?", "tactical")
def _(g):
    x, y = 840, 400
    g.path(f"M{x} {y - 300}l120 130v340l-60 120h-120l-60 -120v-340z", "act", 8, "deep")
    g.path(f"M{x - 120} {y - 40}h240M{x - 120} {y + 130}h240", "dim", 5)
    for s, q in ((-1, 3), (1, 3)):
        for k in range(3):
            g.path(f"M{x + s * (200 + 48 * k)} {y - 200}V{y + 180}", "act" if k < q else "deep", 20)
    with g.part("aim", "the part that we aim at", "frames that part"):
        g.path(f"M{x - 110} {y + 140}h220v28l-56 112h-108l-56 -112z", "look", 0, "look")
        g.path(f"M{x - 190} {y + 190}v-80h80M{x + 190} {y + 190}v-80h-80M{x - 190} {y + 250}v80h80M{x + 190} {y + 250}v80h-80", "ink", 12)


@glass("jump", "Jump drive", "Can we leave yet?", "helm and engineering, while the drive charges")
def _(g):
    x, y = 840, 400
    g.circle(x, y, 290, "deep", 54)
    with g.part("charge", "how far the jump drive is charged", "the ring closes, and then turns white"):
        g.arc(x, y, 290, 0, 252, "line", 54)
    g.ship(x, y, 1.9)


@glass("drive", "Drive", "Is the drive well?", "engineering and the engine room")
def _(g):
    for i, q in enumerate((.72, .74, .70, .95, .73, .71)):
        x = 260 + 232 * i
        g.path(f"M{x} 110V690", "deep", 110)
        with g.part(f"coil_{i + 1}", f"how hot field coil {i + 1} is", "its height; amber above the mark"):
            g.path(f"M{x} {690 - 580 * q:.0f}V690", "look" if q > .85 else "line", 110)
    g.line(150, 197, 1530, 197, "ink", 7, "4 22")


@glass("power", "Power", "Where does the power go?", "engineering and operations")
def _(g):
    for i, (n, q) in enumerate((("Shields", 1.0), ("Weapons", .55), ("Engines", .5), ("Ship", .35))):
        y = 130 + 180 * i
        g.text(110, y + 26, n, 78, at="start")
        g.line(560, y, 1560, y, "deep", 62)
        with g.part("power_" + n.lower(), f"how much power goes to: {n.lower()}", "its length"):
            g.line(560, y, 560 + 1000 * q, y, "ink" if i == 0 else "line", 62)


@glass("signal", "Signal", "Is somebody calling?", "communications")
def _(g):
    pts = [(200 + 8 * i, 400 - 250 * math.exp(-((i - 82) / 42) ** 2) * math.sin(i * .62)) for i in range(160)]
    g.line(140, 400, 1540, 400, "deep", 6)
    with g.part("wave", "the signal that comes in", "moves with the voice; flat when nobody calls"):
        g.path("M" + "L".join(f"{a:.0f} {b:.0f}" for a, b in pts), "ink", 11)


@glass("bearing", "Bearing", "Where does the call come from?", "communications and sciences")
def _(g):
    x, y = 840, 400
    g.circle(x, y, 340, "dim", 5)
    g.ship(x, y, 1.1)
    with g.part("caller", "where the caller is", "turns round the ship"):
        for r in (190, 250, 310):
            g.arc(x, y, r, 38, 74, "look", 20)


@glass("world", "World", "Where could we go down?", "sciences")
def _(g):
    x, y, r = 840, 400, 320
    g.circle(x, y, r, "line", 9, "deep")
    g.path(f"M{x - 250} {y - 198}C{x - 120} {y - 150} {x - 160} {y - 20} {x - 40} {y - 30}S{x + 60} {y + 160} {x - 30} {y + 318}A320 320 0 0 1 {x - 250} {y - 198}z", "dim", 0, "dim")
    with g.part("place_1", "a place where a shuttlecraft can land", "lies on the ground there; the chosen one is ringed"):
        g.circle(x + 120, y - 90, 20, "ink", 0, "ink")
        g.circle(x + 120, y - 90, 50, "ink", 10)
    with g.part("place_2", "another such place", "as place_1"):
        g.circle(x - 90, y + 110, 20, "look", 0, "look")
    with g.part("orbit", "where the ship is", "goes round"):
        g.put(f'<ellipse cx="{x}" cy="{y}" rx="470" ry="120" transform="rotate(-18 {x} {y})" fill="none" stroke="{g.c["line"]}" stroke-width="5" stroke-dasharray="4 20"/>')
        g.path(f"M{x + 446} {y - 190}l24 56l-24 -12l-24 12z", "ink", 0, "ink")


@glass("find", "What the scan found", "Is there anything there?", "sciences and the hand scanner")
def _(g):
    x, y = 840, 400
    for i in range(5):
        g.circle(x, y, 80 + 70 * i, "dim", 4)
    with g.part("trace", "something that is not rock or ice", "shows where it is; grows as the scanner comes nearer"):
        g.circle(x + 150, y - 110, 74, "look", 0, "look", op=.25)
        g.circle(x + 150, y - 110, 40, "look", 0, "look")
    g.path(f"M{x} {y - 26}v52M{x - 26} {y}h52", "ink", 10)


@glass("doors", "Aboard", "Is everybody where they should be?", "operations, security and communications")
def _(g):
    for d in range(4):
        y = 130 + 180 * d
        x0, x1 = 240 + 70 * abs(1.4 - d), 1440 - 70 * abs(1.4 - d)
        n = 7 - (d in (0, 3))
        for i in range(n):
            a, w = x0 + (x1 - x0) * i / n, (x1 - x0) / n - 18
            hot = (d, i) == (2, 4)
            if hot:
                with g.part("call", "a room that needs somebody", "lights that room"):
                    g.path(f"M{a + 9} {y - 62}h{w}v124h{-w}z", "look", 0, "look")
            else:
                g.path(f"M{a + 9:.0f} {y - 62}h{w:.0f}v124h{-w:.0f}z", "dim", 5, "deep")


@glass("heart", "Patient", "Will they live?", "over a bed in the medical bay")
def _(g):
    with g.part("beat", "the patient's heart", "runs to the left with each beat; slows, and stops"):
        g.path("M90 420H420l46 -44l44 44h60l40 60l66 -330l72 420l52 -190l40 40h110l46 -44l44 44h420", "ink", 14)
    with g.part("blood", "how much blood is left", "changes with what the player does, and stands still while they think; the mark is where the patient dies"):
        g.line(90, 690, 1590, 690, "deep", 34)
        g.line(90, 690, 1010, 690, "look", 34)
    g.line(440, 645, 440, 735, "act", 14)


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
            info[id] = dict(name=name, asks=asks, where=where, format=FORMAT[id][0], because=FORMAT[id][1], size=[w, h], parts=g.parts)
    json.dump(dict(about="What each glass in a ship shows. A part is the group with that id in <id>.svg. Redraw it in the engine, or move the groups.", look=LOOK, glass=info), open(os.path.join(OUT, "instruments.json"), "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    print("INSTRUMENTS", len(info), "parts", sum(len(i["parts"]) for i in info.values()))


if __name__ == "__main__":
    main()
