"""The pages of the showcase website, written from what build.py collected (downloads/content.json). web.py saves them."""
import glob
import html
import json
import os
import re

from data import EFFECT_ROOMS, NOTES, OTHERS, SETS, effects_shown

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
REPO = "https://github.com/BachNewton/space-game-assets"
HOME = "https://bachnewton.github.io/space-game-assets/"             # shared links need the full address of their picture
ABOUT = "Ships, people and worlds for a serious space game, to explore in 3D."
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
    "trade": ("#2a1b0c", "#fff3e0", "#f0b964", "#a8702c", "#1d1a24"),
    "mining": ("#241710", "#fbeee4", "#e39a6c", "#8a5636", "#171a22"),
    "shared": ("#160c30", "#f3efff", "#ff8fc7", "#8c4fe0", "#140c33"),
    "effects": ("#170d08", "#fff3e8", "#ffb36b", "#c8641e", "#170d08"),
    "ui": ("#0a1017", "#f5f2eb", "#84c5ff", "#2d5e8c", "#0a1017"),
}
DAY = {"still-reckoning", "long-winter", "second-memory", "unanimous"}
ACTS = [("The ship", ["Ship", "Combat", "Small craft and hangar", "Station", "Damage and wreck"]),
        ("On board", ["Bridge", "View from the bridge", "Engine room", "Medical bay", "Briefing room", "Security", "Officer quarters", "Crew quarters", "Transporter room", "Hallways", "Commons", "Science lab", "Cargo bay", "Airlock"]),
        ("The people", ["Crew", "Away team and people", "Civilians", "Movement", "Spacesuit", "Equipment"]),
        ("The worlds", ["Home world and system", "Capital city"]),
        ("Adrift", ["Derelict", "Beacon and satellites"])]
# chapter: the model that the hangar opens for it
MODEL = {"Small craft and hangar": "{craft}\\.glb", "Station": "{station}\\.glb", "Damage and wreck": "damaged\\.glb", "Bridge": "_bridge\\.glb", "Engine room": "engine_room\\.glb", "Medical bay": "medical_bay\\.glb", "Briefing room": "_briefing\\.glb", "Security": "_security\\.glb", "Officer quarters": "_officer_quarters\\.glb", "Crew quarters": "_crew_quarters\\.glb", "Transporter room": "_transporter\\.glb", "Hallways": "_hallways\\.glb", "Commons": "_commons\\.glb", "Science lab": "_science_lab\\.glb", "Cargo bay": "_cargo\\.glb", "Airlock": "_airlock",
         "Crew": "/crew/|_crew\\.glb", "Away team and people": "_kit\\.glb", "Civilians": "civilian", "Spacesuit": "_eva\\.glb", "Equipment": "/equipment/", "Capital city": "capital\\.glb", "Derelict": "derelict\\.glb",
         "Beacon and satellites": "beacon\\.glb", "Ship": "{ship}\\.glb"}
FONTS = '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Albert+Sans:wght@400..600&family=Antonio:wght@600&display=block">'

HELM = ('<div class="helm"><button type="button" class="back" aria-label="Back"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 15.5l7-7 7 7"/></svg></button>'
        '<button type="button" class="on" aria-label="Next"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 8.5l7 7 7-7"/></svg></button></div>')


def shell(name, body, host, up="", look=None, scripts=(), kind="", day=False):
    colors = f"<style>:root{{--ground:{look[0]};--ink:{look[1]};--light:{look[2]}}}</style>" if look else ""
    maps = f'<script type="importmap">{{"imports":{{"three":"./{up}viewer/three/three.module.js","three/addons/":"./{up}viewer/three/addons/"}}}}</script>'
    run = "".join(f'<script type="module" src="{up}{s}"></script>' for s in scripts)
    return (f'<!DOCTYPE html><html lang="en"{" class=day" if day else ""}><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(name)}</title>'
            f'<link rel="icon" href="{up}site/icon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="{up}site/icon.png"><meta name="description" content="{ABOUT}">'
            f'<meta property="og:type" content="website"><meta property="og:site_name" content="Space Game Assets"><meta property="og:title" content="{esc(name)}"><meta property="og:description" content="{ABOUT}">'
            f'<meta property="og:image" content="{HOME}site/share.jpg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="A long white starship in front of a blue nebula"><meta name="twitter:card" content="summary_large_image">'
            f'<meta name="models" content="{host}">{FONTS}<link rel="stylesheet" href="{up}site/style.css">{colors}{maps}{run}</head><body class="{kind}">{body}</body></html>')


class Site:
    def __init__(self, host):
        self.host = host
        self.sets = json.load(open(os.path.join(ROOT, "downloads", "content.json"), encoding="utf-8"))
        self.by = {s["folder"]: s for s in self.sets}
        self.sky = json.load(open(os.path.join(ROOT, "star-map.json"), encoding="utf-8"))

    def pages(self):
        out = {"index.html": self.home(), "engineer-notes.html": self.notes()}
        for n, s in enumerate(self.sets):
            out[s["there"] + "/index.html"] = self.culture(n, s)
        return out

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
            stops += (f'<section class="stop" id="{folder}" data-set="{folder}" data-species="{esc(species)}" data-at="{",".join(map(str, p["xyz"]))}" data-reach="{p["reach_ly"]}" data-light="{color}" data-sky="{look[3]},{look[4]}" style="--light:{color}"><div>'
                      f'<p class="who">{esc(species)}, {esc(culture)}</p><h2>{esc(name)}</h2><p class="tale">{esc(story)}</p><p class="ties">{ties}.</p><a class="go" href="{esc(s["there"])}/index.html">Go aboard</a></div></section>')
        ports = ""
        for folder in ("made-people", "civilian-ships", "trade", "mining", "shared", "effects", "ui"):
            s = self.by[folder]
            ports += (f'<section class="port view after" id="{folder}"><img loading="lazy" src="{esc(s["there"])}/Pictures/{esc(s["hero"])}" alt=""><div><h2>{esc(s["name"])}</h2><p class="tale">{esc(s["story"])}</p>'
                      f'<a class="go" href="{esc(s["there"])}/index.html">Go and see</a></div></section>')
        ports += (f'<section class="port view plain after" id="download"><div><h2>Take it with you</h2><p class="tale">The models and the scripts that build them are on GitHub, in a format any engine can read. You may download them to try them out. To use them in a game or anything else, <a href="{REPO}/blob/main/LICENSE.md">ask for permission first</a>.</p>'
                  f'<p class="cue"><a class="go" href="{REPO}/releases/latest">Download the models</a><a class="go quiet" href="engineer-notes.html">Notes for engineers</a></p></div></section>')
        key = "".join(f'<span style="--c:{c};--dash:{d}">{n}</span>' for (n, c), d in zip(KINDS.values(), ("solid", "dotted", "dashed", "solid")))
        ties = json.dumps([{"between": b["between"], "kind": b["kind"]} for b in self.sky["borders"]])
        body = (f'<canvas id="sky" aria-hidden="true"></canvas>'
                f'<header class="launch here"><div><h1>Space Game Assets</h1><p>Ships, people and worlds for one serious space game. Thirteen cultures explore, trade, bargain and fight, and each of them wants something that another cannot give up.</p><p class="cue"><a class="go" href="#{SETS[0][0]}">Fly out</a></p></div></header>'
                f'<main>{stops}{ports}</main><div id="names"></div><div class="key">{key}<p>Drag to turn, scroll or pinch to zoom, pick a star to fly there. The positions are provisional and may move once the game has an engine.</p></div>'
                f'<nav class="bridge"><a href="index.html">Space Game Assets</a><div><a class="all" href="#made-people">Everything else</a><button type="button" id="chart" aria-pressed="false">Star chart</button></div></nav>'
                f'<div class="dots"></div>{HELM}<script type="application/json" id="ties">{ties}</script>')
        return shell("Space Game Assets", body, self.host, scripts=("site/home.js",), kind="home app")

    def scene(self, s, tab, chapter, shots, names):
        """One full-screen view: pictures, each a button in the strip."""
        see = "{effect}" if s["folder"] == "effects" else MODEL.get(chapter)
        if chapter == "Damage and wreck" and not glob.glob(os.path.join(ROOT, s["folder"], "**", "*_damaged.glb"), recursive=True):
            see = None                                                 # a ship in breakaway sections: too heavy for a page, and only a game knows which of its parts to show
        if s["folder"] == "effects":                                 # plays the one whose picture is up
            names = {"effect": slug(chapter)}
        elif s["folder"] not in names["cultures"]:
            see = {"Crew": "tender_crew", "Civilians": "likewise_civilian", "Away team and people": "likewise_kit", "Spacesuit": "tender_eva"}.get(chapter)
        button = f'<button type="button" class="go" data-see="{esc(see.format(**names))}">{"Play it" if s["folder"] == "effects" else "See it in 3D"}</button>' if see else ""
        strip = ""
        for f, t in shots:
            strip += f'<button type="button" data-href="Pictures/{esc(f)}" title="{esc(t)}"><img data-src="Thumbnails/{esc(f)}" alt=""></button>'
        return (f'<section class="view scene" id="{slug(chapter)}" data-tab="{slug(tab)}"><div class="media"></div><div class="over"><div class="say"><h2>{esc(chapter)}</h2><p class="what"></p></div>{button}</div><div class="strip">{strip}</div></section>')

    def effects(self, s):
        """What the page of effects plays: its choices, the still of each, and the rooms around them."""
        craft = json.load(open(os.path.join(ROOT, "effects", "engines.json"), encoding="utf-8"))["craft"]
        species = {x[0]: x[2] for x in SETS}
        who = lambda c: species[craft[f"{c}_ship"]["model"].split("/")[0]]
        groups, transporter = effects_shown(ROOT)
        stills = {(g, t): f for g, shots in s["got"].items() for f, t in shots}
        out = [dict(name=g, effects=[dict(id=i, name=n, text=t, kinds=ks, view=still[1], cultures=[[c, who(c)] for c in cs], still=stills.get((g, n), s["hero"])) for i, n, t, ks, cs, still in l]) for g, l in groups]
        return dict(rooms=EFFECT_ROOMS, transporterRoom=transporter, groups=out)

    def culture(self, n, s):
        folder, got = s["folder"], s["got"]
        one = next((x for x in SETS if x[0] == folder), None)
        look, name = LOOK[folder], s["name"]
        names = {"cultures": {x[0] for x in SETS}}
        if one:
            names |= {"ship": one[8][0], "craft": one[8][1], "station": one[8][2]}
            acts = [(a, [(c, got[c]) for c in cs if c in got]) for a, cs in ACTS]
        elif folder == "made-people":
            acts = [("The people", [(c, got[c]) for c in ACTS[2][1] if c in got])]
        elif folder == "effects":
            acts = [(g, [(g, got[g])]) for g, _ in effects_shown(ROOT)[0] if g in got]
        elif folder == "ui":
            signs = ("Icons", "Emblems", "Drafts of a mark", "Lettering")
            acts = [("Screens", [(c, x) for c, x in got.items() if c not in signs]), ("Signs and letters", [(c, got[c]) for c in signs if c in got])]
        else:                                                        # a set without chapters
            acts = [("Pictures", [("Pictures", [x for c in got.values() for x in c])])]
        acts = [(a, cs) for a, cs in acts if cs]
        hero = f'<img src="Pictures/{esc(s["hero"])}" alt="">'
        who = f'<p class="who">{esc(one[2])}, {esc(one[3])}</p>' if one else ""
        facts = ""
        if one:
            nice = lambda k: k.replace("_", " ").title().replace(" Of ", " of ")
            facts = "<dl>" + "".join(f"<div><dt>{a}</dt><dd>{esc(b)}</dd></div>" for a, b in (("Purpose", one[6]), ("Length", one[5]), ("Small craft", nice(one[8][1])), ("Station", nice(one[8][2])), ("Home world", one[9])) if b) + "</dl>"
        body = f'<section class="view arrive" id="arrive" data-tab="about">{hero}<div>{who}<h1>{esc(name)}</h1></div></section>'
        body += f'<section class="view about long" id="about" data-tab="about"><p class="tale">{esc(s["story"])}</p>{facts}</section>'
        play = folder == "effects"
        lamp = look[2] if folder not in DAY else look[3]
        models = folder != "ui"
        body += "" if not models else (f'<section class="view live" id="live" data-tab="live" data-set="{folder}" style="--lamp:{lamp};--light:{one[4] if one else look[2]}"><div class="stage"><img data-src="Pictures/{esc(s["hero"])}" alt=""><button type="button" class="go open" disabled>{"Play the effects" if play else "Open the hangar"}</button></div>'
                 '<div class="title"><b></b><span class="say" role="status">{"" if play else "Finding the models"}</span></div><button type="button" class="full">Full screen</button><div class="desk"><div class="clips" hidden></div>' + '<div class="clips who" hidden></div>' * play + '<div class="pick"></div></div></section>')
        if play:
            body += f'<script type="application/json" id="effects">{json.dumps(self.effects(s), ensure_ascii=False).replace("</", "<\\/")}</script>'
        for a, cs in acts:
            body += "".join(self.scene(s, a, c, shots, names) for c, shots in cs)
        if one:
            rows = ""
            for kind, other, state in sorted(self.ties(folder), key=lambda t: list(KINDS).index(t[0])):
                who = f'<a href="../{esc(self.by[other]["there"])}/index.html">{esc(self.by[other]["species"])}</a>' if other in self.by else "Everyone"
                rows += f'<li><b>{who}</b><span style="--c:{KINDS[kind][1]}">{KINDS[kind][0]}</span><p>{esc(state)}.</p></li>'
            body += f'<section class="view ties3 long" id="relations" data-tab="relations"><h2>Allies and enemies</h2><ul>{rows}</ul></section>'
        to = self.sets[(n + 1) % len(self.sets)]
        body += f'<a class="view next" id="next" data-tab="next" href="../{esc(to["there"])}/index.html"><img data-src="../{esc(to["there"])}/Pictures/{esc(to["hero"])}" alt=""><div><p>Fly on to</p><b>{esc(to["name"])}</b></div></a>'
        links = [("About", "about")] + [("In 3D", "live")] * models + [(a, slug(a)) for a, _ in acts] + ([("Allies and enemies", "relations")] if one else [])
        return shell(name, self.bar(f"../index.html#{folder}", "All cultures", links) + f"<main>{body}</main>{HELM}", self.host, "../", look, ("site/culture.js", "viewer/effects.js" if play else "viewer/viewer.js")[:1 + models], kind="app deck" if models else "app deck sheets", day=folder in DAY)

    def bar(self, to, text, links):
        tabs = "".join(f'<a href="#{i}" data-tab="{i}">{esc(a)}</a>' for a, i in links)
        return f'<nav class="bar2"><a class="home" href="{to}">{text}</a><div class="tabs">{tabs}</div></nav>'

    def notes(self):
        lists = [(t, "".join(f"<li>{x}</li>" for x in l)) for t, l in NOTES]
        lists = [(t, re.sub(r"<li>This folder holds pictures\..*?</li>", f'<li>The finished models are zip files, one per culture, on the <a href="{REPO}/releases/latest">release page</a>. The 3D views on this site use the same files.</li>', l)) for t, l in lists]
        assert "release page" in "".join(l for _, l in lists)
        body = "".join(f'<section class="view notes long" id="{slug(t)}" data-tab="{slug(t)}"><h2>{esc(t)}</h2><ul>{l}</ul></section>' for t, l in lists)
        return shell("Notes for engineers", self.bar("index.html", "All cultures", [(t, slug(t)) for t, _ in lists]) + f"<main>{body}</main>{HELM}", self.host, scripts=("site/culture.js",), kind="app deck")
