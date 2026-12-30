"""The pages of the showcase website, written from what build.py collected (downloads/content.json). web.py saves them."""
import html
import json
import os
import re

from data import NOTES, OTHERS, SETS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
REPO = "https://github.com/BachNewton/space-game-assets"
esc = html.escape
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
KINDS = {"ally": ("Allies", "#6fe0a4"), "trade": ("Trade", "#f2cf78"), "rival": ("Rivals", "#ff9a52"), "conflict": ("At war", "#ff4d5e")}

# folder: (page ground, page ink, light on that ground, bright clouds, deep clouds). A pale ground makes a daylight page.
LOOK = {
    "common-resolve": ("#0a1a38", "#f2f6ff", "#7fb2ff", "#3f7fd8", "#0b1c4a"),
    "open-horizon": ("#06363c", "#fff6e4", "#ffb347", "#ff9a4a", "#0b5a66"),
    "still-reckoning": ("#ece5d2", "#29261d", "#7a5a12", "#cdbf95", "#3b3a34"),
    "unspoken-answer": ("#260b22", "#ffeaf4", "#ff7db6", "#c2306f", "#1f0b33"),
    "oathkeepers-anvil": ("#2b0d08", "#ffeee4", "#ff7a48", "#d8401a", "#2a0705"),
    "borrowed-fortune": ("#04393a", "#e9fffb", "#ff9c6b", "#22b3b0", "#0c2f52"),
    "compound-interest": ("#2a1c06", "#fff5dc", "#f2c14e", "#c98a1e", "#3a1430"),
    "long-winter": ("#dfe9ee", "#12242e", "#b23a30", "#a9cbdc", "#24465c"),
    "standing-order": ("#1d2011", "#f4f6df", "#d3e05a", "#808c2a", "#171c10"),
    "lamp-unbroken": ("#321a10", "#fff1de", "#ffb05c", "#ee8a30", "#33203e"),
    "second-memory": ("#e6dff0", "#2a1d42", "#6a3fc0", "#8c66d6", "#1c2f4f"),
    "foregone-conclusion": ("#141033", "#f1f0ff", "#c8f04a", "#5a49c9", "#0c1f2a"),
    "unanimous": ("#eef0f4", "#15181f", "#3a4664", "#aeb9d2", "#161a24"),
    "made-people": ("#0a2b22", "#ebfff5", "#5fe39a", "#2f9a6a", "#0a2b33"),
    "civilian-ships": ("#1a2430", "#f1f5fa", "#ffc05e", "#5b7690", "#1a2430"),
    "shared": ("#160c30", "#f3efff", "#ff8fc7", "#8c4fe0", "#140c33"),
}
DAY = {"still-reckoning", "long-winter", "second-memory", "unanimous"}
ACTS = [("The ship", ["Ship", "Combat", "Small craft and hangar", "Station", "Damage and wreck"]),
        ("On board", ["Bridge", "View from the bridge", "Engine room", "Medical bay", "Airlock"]),
        ("The people", ["Crew", "Away team and people", "Civilians", "Movement", "Spacesuit", "Equipment"]),
        ("The worlds", ["Home world and system", "Capital city"]),
        ("Adrift", ["Derelict", "Beacon and satellites"])]
# chapter: the model that the hangar opens for it
MODEL = {"Small craft and hangar": "{craft}\\.glb", "Station": "{station}\\.glb", "Damage and wreck": "damaged\\.glb", "Bridge": "_bridge\\.glb", "Engine room": "engine_room\\.glb", "Medical bay": "medical_bay\\.glb",
         "Crew": "/crew/|_crew\\.glb", "Away team and people": "_kit\\.glb", "Civilians": "civilian", "Spacesuit": "_eva\\.glb", "Equipment": "/equipment/", "Capital city": "capital\\.glb", "Derelict": "derelict\\.glb",
         "Beacon and satellites": "beacon\\.glb", "Ship": "{ship}\\.glb"}
FONTS = '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Albert+Sans:wght@400..600&family=Antonio:wght@600&display=swap">'


def shell(name, body, host, up="", look=None, scripts=(), kind="", day=False):
    colors = f"<style>:root{{--ground:{look[0]};--ink:{look[1]};--light:{look[2]}}}</style>" if look else ""
    maps = f'<script type="importmap">{{"imports":{{"three":"./{up}viewer/three/three.module.js","three/addons/":"./{up}viewer/three/addons/"}}}}</script>'
    run = "".join(f'<script type="module" src="{up}{s}"></script>' for s in scripts)
    return (f'<!DOCTYPE html><html lang="en"{" class=day" if day else ""}><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(name)}</title>'
            f'<meta name="models" content="{host}">{FONTS}<link rel="stylesheet" href="{up}site/style.css">{colors}{maps}{run}</head><body class="{kind}">{body}</body></html>')


class Site:
    def __init__(self, host):
        self.host, self.films = host, []                             # films: (source, place on the host, poster)
        self.sets = json.load(open(os.path.join(ROOT, "downloads", "content.json"), encoding="utf-8"))
        self.by = {s["folder"]: s for s in self.sets}
        self.sky = json.load(open(os.path.join(ROOT, "star-map.json"), encoding="utf-8"))

    def pages(self):
        out = {"index.html": self.home(), "engineer-notes.html": self.notes()}
        for n, s in enumerate(self.sets):
            out[s["there"] + "/index.html"] = self.culture(n, s)
        return out

    def video(self, s, file, up=""):
        n, k = s["there"][:2], slug(file[:-4])
        f = (f'{s["there"]}/Films/{file}', f"films/{n}/{k}.mp4", f'{s["there"]}/Posters/{k}.jpg')
        if f not in self.films:
            self.films.append(f)
        return f'<video muted loop playsinline preload="none" poster="{f"Posters/{k}.jpg" if up is None else up + esc(f[2])}" src="{self.host}{f[1]}"></video>'

    def ties(self, folder):
        for b in self.sky["borders"]:
            x, y = b["between"]
            if folder in (x, y) or y == "everyone":
                yield b["kind"], (y if folder == x else x), b["state"][0].upper() + b["state"][1:]

    def home(self):
        places = {x["folder"]: x for x in self.sky["systems"]}
        stops = ""
        for ship, s in ((x, self.by[x[0]]) for x in SETS):
            folder, name, species, culture, color, length, purpose, story, three, home = ship
            p, look = places[folder], LOOK[folder]
            groups = {}
            for kind, other, _ in self.ties(folder):
                groups.setdefault(kind, []).append("everyone" if other == "everyone" else self.by[other]["species"])
            ties = ". ".join(f'<b>{KINDS[k][0]}:</b> {esc(", ".join(v))}' for k, v in sorted(groups.items(), key=lambda g: list(KINDS).index(g[0])))
            stops += (f'<section class="stop" data-set="{folder}" data-species="{esc(species)}" data-at="{",".join(map(str, p["xyz"]))}" data-reach="{p["reach_ly"]}" data-light="{color}" data-sky="{look[3]},{look[4]}" style="--light:{color}"><div>'
                      f'<p class="who">{esc(species)}, {esc(culture)}</p><h2>{esc(name)}</h2><p class="tale">{esc(story)}</p><p class="ties">{ties}.</p><a class="go" href="{esc(s["there"])}/index.html">Go aboard</a></div></section>')
        trio = ""
        for folder, film, text in (("made-people", "The crew talking.mp4", None), ("civilian-ships", None, None), ("shared", "System blast.mp4", None)):
            s = self.by[folder]
            film = film if film in [f for f, _ in s["films"]] else s["films"][0][0]
            trio += f'<a href="{esc(s["there"])}/index.html">{self.video(s, film)}<div><h3>{esc(s["name"])}</h3><p>{esc(s["story"])}</p></div></a>'
        key = "".join(f'<span style="--c:{c};--dash:{d}">{n}</span>' for (n, c), d in zip(KINDS.values(), ("solid", "dotted", "dashed", "solid")))
        ties = json.dumps([{"between": b["between"], "kind": b["kind"]} for b in self.sky["borders"]])
        body = (f'<canvas id="sky" aria-hidden="true"></canvas><nav class="bridge"><a href="#top">Thirteen cultures</a><div><a class="all" href="#more">Everything else</a><button type="button" id="chart" aria-pressed="false">Star chart</button></div></nav>'
                f'<div id="names"></div><div class="key">{key}<p>Drag to turn, scroll or pinch to zoom, pick a star to fly there. The positions are provisional and may move once the game has an engine.</p></div>'
                f'<header class="launch" id="top"><div><h1>Thirteen cultures, one sky</h1><p>Ships, people and worlds made to share one game. Some are allies, some trade, and some are at war.</p><p class="cue"><a class="go" href="#first">Fly out</a></p></div></header>'
                f'<main>{stops.replace("<section", "<section id=first", 1)}</main>'
                f'<div class="after" id="more"><h2>And the space between them</h2><div class="trio">{trio}</div><div class="foot"><h3>Take it with you</h3><p>Every model is free to download and works in any engine. The models and the scripts that build them are <a href="{REPO}">on GitHub</a>, and the <a href="engineer-notes.html">notes for engineers</a> say what to know before loading any.</p></div></div>'
                f'<script type="application/json" id="ties">{ties}</script>')
        return shell("Thirteen cultures, one sky", body, self.host, scripts=("site/home.js", "site/culture.js"), kind="home")

    def scene(self, s, chapter, shots, films, names):
        pics = [f'<a class="shot" href="Pictures/{esc(f)}" data-name="{esc(t)}">' + "{}</a>" for f, t in shots]
        see = MODEL.get(chapter)
        if s["folder"] not in names["cultures"]:
            see = {"Crew": "tender_crew", "Civilians": "likewise_civilian", "Away team and people": "likewise_kit", "Spacesuit": "tender_eva"}.get(chapter)
        button = f'<button type="button" class="go quiet" data-see="{esc(see.format(**names))}">See it in 3D</button>' if see else ""
        if films:
            lead, rest = f'<div class="lead">{self.video(s, films[0][0], None)}</div>', list(zip(shots, pics))
        else:
            lead = f'<div class="lead">{pics[0].format(f"""<img loading="lazy" src="Pictures/{esc(shots[0][0])}" alt="{esc(shots[0][1])}">""")}</div>'
            rest = list(zip(shots, pics))[1:]
        roll = "".join(p.format(f'<img loading="lazy" src="Thumbnails/{esc(f)}" alt="{esc(t)}">') for (f, t), p in rest)
        wall = '<div class="wall">' + "".join(self.video(s, f, None) for f, _ in films[1:]) + "</div>" if films[1:] else ""
        return f'<div class="scene">{lead}<div class="cap"><h3>{esc(chapter)}</h3>{button}</div>{wall}{f"""<div class="roll">{roll}</div>""" if roll else ""}</div>'

    def culture(self, n, s):
        folder, got = s["folder"], s["got"]
        one = next((x for x in SETS if x[0] == folder), None)
        look, name = LOOK[folder], s["name"]
        names = {"cultures": {x[0] for x in SETS}}
        films = {}
        for f, t in s["films"]:
            where = next((c for w, c in (("the small craft", "Small craft and hangar"), ("the station", "Station"), ("walking", "Away team and people"), ("talking", "Crew"), ("movement", "Movement"), ("night", "Home world and system"), ("low orbit", "Home world and system")) if w in t), "")
            films.setdefault(where, []).append((f, t))
        lead = films.pop("", [])
        if one:
            names |= {"ship": one[8][0], "craft": one[8][1], "station": one[8][2]}
            acts = [(a, [c for c in cs if c in got]) for a, cs in ACTS]
        elif folder == "made-people":
            acts = [("The people", [c for c in ACTS[2][1] if c in got])]
        else:
            acts = []
        hero = self.video(s, lead[0][0], None) if lead else (self.video(s, s["films"][0][0], None) if s["films"] else f'<img src="Pictures/{esc(s["hero"])}" alt="">')
        body = f'<nav class="top"><a href="../index.html">All cultures</a><a href="../engineer-notes.html">Notes for engineers</a></nav><header class="arrive">{hero}<div>'
        body += f'<p class="who">{esc(one[2])}, {esc(one[3])}</p>' if one else ""
        body += f'<h1>{esc(name)}</h1></div></header><main><section class="about"><p class="tale">{esc(s["story"])}</p>'
        if one:
            nice = lambda k: k.replace("_", " ").title().replace(" Of ", " of ")
            facts = (("Purpose", one[6]), ("Length", one[5]), ("Small craft", nice(one[8][1])), ("Station", nice(one[8][2])), ("Home world", one[9]))
            body += "<dl>" + "".join(f"<div><dt>{a}</dt><dd>{esc(b)}</dd></div>" for a, b in facts if b) + "</dl>"
        body += "</section>"
        poster = f'Pictures/{esc(s["hero"])}'
        live = (f'<section class="live" id="live" data-set="{folder}" style="--lamp:{look[2] if folder not in DAY else look[3]};--light:{one[4] if one else look[2]}"><div class="stage"><img loading="lazy" src="{poster}" alt=""><button type="button" class="go open" disabled>Open the hangar</button></div>'
                '<div class="title"><b></b><span class="say" role="status">Finding the models</span></div><button type="button" class="full">Full screen</button><div class="desk"><div class="clips" hidden></div><div class="pick"></div></div></section>')
        acts = [(a, cs) for a, cs in acts if cs]
        links = [("In 3D", "live")] + [(a, slug(a)) for a, _ in acts] + ([("Allies and enemies", "ties3")] if one else [])
        body += ('<nav class="acts">' + "".join(f'<a href="#{i}">{esc(a)}</a>' for a, i in links) + "</nav>" if len(links) > 2 else "") + live
        for a, cs in acts:
            body += f'<section class="act" id="{slug(a)}"><h2>{esc(a)}</h2>' + "".join(self.scene(s, c, got[c], films.pop(c, []), names) for c in cs) + "</section>"
        left = [f for v in films.values() for f in v] + lead[1:]
        if not acts:                                                 # a set without chapters: its films, then every picture
            pics = [x for c in got.values() for x in c]
            body += '<section class="act"><div class="wall">' + "".join(f'<figure>{self.video(s, f, None)}<figcaption>{esc(t)}</figcaption></figure>' for f, t in s["films"]) + "</div><div class=\"wall\">"
            body += "".join(f'<a class="shot" href="Pictures/{esc(f)}" data-name="{esc(t)}"><img loading="lazy" src="Thumbnails/{esc(f)}" alt="{esc(t)}" style="width:100%"></a>' for f, t in pics) + "</div></section>"
        elif left:
            body += '<section class="act"><div class="wall">' + "".join(self.video(s, f, None) for f, _ in left) + "</div></section>"
        if one:
            rows = ""
            for kind, other, state in sorted(self.ties(folder), key=lambda t: list(KINDS).index(t[0])):
                who = f'<a href="../{esc(self.by[other]["there"])}/index.html">{esc(self.by[other]["species"])}</a>' if other in self.by else "Everyone"
                rows += f'<li><b>{who}</b><span style="--c:{KINDS[kind][1]}">{KINDS[kind][0]}</span><p>{esc(state)}.</p></li>'
            body += f'<section class="ties3" id="ties3"><h2>Allies and enemies</h2><ul>{rows}</ul></section>'
        to = self.sets[(n + 1) % len(self.sets)]
        body += f'</main><a class="next" href="../{esc(to["there"])}/index.html"><img loading="lazy" src="../{esc(to["there"])}/Pictures/{esc(to["hero"])}" alt=""><div><p>Fly on to</p><b>{esc(to["name"])}</b></div></a>'
        return shell(name, body, self.host, "../", look, ("site/culture.js", "viewer/viewer.js"), day=folder in DAY)

    def notes(self):
        lists = "".join(f"<section><h2>{esc(t)}</h2><ul>" + "".join(f"<li>{x}</li>" for x in l) + "</ul></section>" for t, l in NOTES)
        lists, n = re.subn(r"<li>This folder holds pictures and films\..*?</li>", f'<li>The finished models are zip files, one per culture, on the <a href="{REPO}/releases/latest">release page</a>. The 3D views on this site use the same files.</li>', lists)
        assert n == 1
        return shell("Notes for engineers", f'<nav class="top" style="color:inherit"><a href="index.html">All cultures</a></nav><main class="notes"><h1>Notes for engineers</h1><p>What to know before loading the models into a game.</p>{lists}</main>', self.host)
