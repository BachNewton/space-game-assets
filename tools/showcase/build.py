"""python build.py [test] : gathers every finished picture and film into the showcase folder in Downloads, with pages to browse them. Safe to run again."""
import glob, html, json, os, re, shutil, sys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from data import *
HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(os.path.expanduser("~"), "Downloads", "Starship Universe Showcase")
MARK = os.path.join(OUT, "index.html")
if os.path.exists(OUT) and os.listdir(OUT) and not os.path.exists(MARK):
    sys.exit("That folder exists and isn't ours: " + OUT)
esc = html.escape
root = lambda f: os.path.join(P, f)
SMALL = {"aa", "of", "the", "at", "on", "and", "in", "out", "from", "to"}


def title(name, home):
    t = re.sub(r"^\d+b?c?_", "", name)
    t = re.sub(r"^orbit_", "low orbit: ", t).replace("eva_", "spacesuit ")
    t = t.replace("_", " ")
    if t.startswith("low orbit: "):
        return "Low orbit: " + t[11:].title()
    t = {"home day": f"{home} by day", "home night": f"{home} by night", "system": "The whole system", "hero": "The ship", "people crew": "a full crew from the kit", "people close": "faces from the kit", "people civilians": "civilians from the kit",
         "likewise crew": "a full Likewise crew", "tenders crew": "Tenders, no two alike", "combat": "weapons and shield", "station hero": "the station"}.get(t, t)
    return t[0].upper() + t[1:]


def chapter(name):
    n = re.sub(r"^\d+", "", name)
    return next(c for c, words in CHAPTERS if any(w in n for w in words))


jobs, wanted = [], set()


def picture(src, dst):
    wanted.update((dst, os.path.join(os.path.dirname(os.path.dirname(dst)), "Thumbnails", os.path.basename(dst))))
    jobs.append((src, dst))


def convert(j):
    src, dst = j
    small = os.path.join(os.path.dirname(os.path.dirname(dst)), "Thumbnails", os.path.basename(dst))
    if os.path.exists(small) and os.path.getmtime(small) > os.path.getmtime(src):
        return
    im = Image.open(src).convert("RGB")
    im.save(dst, quality=90, optimize=True)
    im.thumbnail((720, 720))
    im.save(small, quality=82, optimize=True)


def film(src, dst):
    wanted.add(dst)
    if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src):
        shutil.copyfile(src, dst)


CSS = open(os.path.join(HERE, "style.css"), encoding="utf-8").read()
JS = open(os.path.join(HERE, "view.js"), encoding="utf-8").read()


def page(name, body, color="#9fb4c8", up=""):
    return f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(name)}</title><style>:root{{--light:{color}}}{CSS}</style></head><body>{body}<script>{JS}</script></body></html>'


def save(path, text):
    wanted.add(path)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


count = [0, 0]


def collect(n, folder, name, home, films):
    """Copies one set; returns its folder name, chapters and films."""
    there = f"{n:02d} {name}"
    d = os.path.join(OUT, there)
    for k in ("Pictures", "Thumbnails", "Films"):
        os.makedirs(os.path.join(d, k), exist_ok=True)
    src = sorted(glob.glob(os.path.join(root(folder), "renders", "*.png")), key=lambda f: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", os.path.basename(f))])
    src += sorted(glob.glob(os.path.join(root(folder), "home-system", "renders", "*.png"))) + sorted(glob.glob(os.path.join(root(folder), "home-system", "renders", "orbit", "*.png")))
    got = {}
    for f in src:
        b = os.path.basename(f)[:-4]
        c = chapter(b) if folder not in ("civilian-ships", "shared") else name
        t = title(b, home)
        file = re.sub(r'[\\/:*?"<>|]', "", t if c == name or t.lower().startswith(c.split()[0].lower()[:5]) else f"{c} - {t}") + ".jpg"
        if any(file == x[0] for x in got.get(c, [])):
            file = file[:-4] + " " + b.split("_")[0] + ".jpg"
        picture(f, os.path.join(d, "Pictures", file))
        got.setdefault(c, []).append((file, t))
        count[0] += 1
    vids = []
    for f, t in films:
        s = os.path.join(root(folder), "video", f + ".mp4")
        if os.path.exists(s):
            film(s, os.path.join(d, "Films", t + ".mp4"))
            vids.append((t + ".mp4", t))
            count[1] += 1
        else:
            print("MISSING film", folder, f)
    return there, got, vids


def gallery(got, vids):
    s = ""
    if vids:
        s += '<section id="films"><h2>Films</h2><div class="films">' + "".join(f'<figure><video controls preload="metadata" src="Films/{esc(f)}#t=3"></video><figcaption>{esc(t)}</figcaption></figure>' for f, t in vids) + "</div></section>"
    for c in sorted(got, key=lambda c: ORDER.index(c) if c in ORDER else 99):
        s += f'<section id="{re.sub("[^a-z]", "", c.lower())}"><h2>{esc(c)}</h2><div class="shots">' + "".join(
            f'<a href="Pictures/{esc(f)}"><img loading="lazy" src="Thumbnails/{esc(f)}" alt="{esc(t)}"><span>{esc(t)}</span></a>' for f, t in got[c]) + "</div></section>"
    return s


def contents(got, vids):
    ch = (["Films"] if vids else []) + sorted(got, key=lambda c: ORDER.index(c) if c in ORDER else 99)
    return '<nav class="jump">' + "".join(f'<a href="#{re.sub("[^a-z]", "", c.lower())}">{esc(c)}</a>' for c in ch) + "</nav>" if len(ch) > 2 else ""


os.makedirs(OUT, exist_ok=True)
MOVES = [("people_walk", "Away team walking"), ("people_talk", "The crew talking"), ("people_moves", "Every movement")]
nice = lambda s: " ".join(w if w in SMALL and i else w.capitalize() for i, w in enumerate(s.split("_")))
cards, places = [], {}
sky = json.load(open(os.path.join(P, "star-map.json"), encoding="utf-8"))
KINDS = {"ally": "Allies", "trade": "Trade", "rival": "Rivals", "conflict": "In conflict"}
WHO = {s[0]: s[2] for s in SETS} | {"everyone": "Everyone"}
WHERE = {s[0]: f"{i:02d} {s[1]} ({s[2]})" for i, s in enumerate(SETS, 1)}
capital = lambda t: t[0].upper() + t[1:]


def person(folder, up):
    return f'<a href="{up}{esc(WHERE[folder])}/index.html">{esc(WHO[folder])}</a>' if folder in WHERE else WHO[folder]


def relations(folder=None):
    """How the cultures stand with each other: all of it, or one culture's share."""
    s = ""
    for kind, name in KINDS.items():
        rows = ""
        for b in sky["borders"]:
            x, y = b["between"]
            if b["kind"] == kind and (not folder or folder in (x, y) or (y == "everyone")):
                other = f'{person(x, "")} and {person(y, "").replace("Everyone", "everyone")}' if not folder else person(y if folder == x else x, "../")
                rows += f'<li><b>{other}</b> {esc(capital(b["state"]))}.</li>'
        s += f'<div class="{kind}"><h3>{name}</h3><ul>{rows}</ul></div>' if rows else ""
    return f'<section id="relations" class="relations"><h2>{"How they get along" if not folder else "Friends and enemies"}</h2><div>{s}</div></section>'


for i, (folder, ship, species, culture, color, length, purpose, story, three, home) in enumerate(SETS, 1):
    films = [(three[0], f"{ship}, the ship"), (three[1], f"{nice(three[1])}, the small craft"), (three[2], f"{nice(three[2])}, the station"), *MOVES, ("home_world", f"{home}, day into night"), ("low_orbit", f"{home} from low orbit")]
    there, got, vids = collect(i, folder, f"{ship} ({species})", home, films)
    hero = next(f for f, t in got["Ship"] if t == "The ship")
    facts = "".join(f"<div><dt>{a}</dt><dd>{esc(b)}</dd></div>" for a, b in (("People", species), ("Culture", culture), ("Purpose", purpose), ("Length", length), ("Small craft", nice(three[1])), ("Station", nice(three[2])), ("Home world", home)) if b)
    save(os.path.join(OUT, there, "index.html"), page(ship, f'<header class="set"><img src="Pictures/{esc(hero)}" alt="{esc(ship)}"><div><a class="back" href="../index.html">All cultures</a><h1>{esc(ship)}</h1><p>{esc(story)}</p></div></header><main><dl class="facts">{facts}</dl>{contents(got, vids)}{relations(folder)}{gallery(got, vids)}</main>', color))
    cards.append(f'<a class="card" style="--light:{color}" href="{esc(there)}/index.html"><img loading="lazy" src="{esc(there)}/Thumbnails/{esc(hero)}" alt=""><b>{esc(ship)}</b><i>{esc(species)}. {esc(purpose)}.</i></a>')
    places[folder] = (ship, species, color, f"{there}/index.html")
more = []
for i, (folder, name, sub, color, story) in enumerate(OTHERS, len(SETS) + 1):
    films = {"made-people": MOVES, "civilian-ships": list(CIVIL.items()), "shared": [("explosion_hit_small", "Small hit"), ("explosion_shield_impact", "Shield impact"), ("explosion_system_blast", "System blast"), ("explosion_ship_destroyed", "Ship destroyed")]}[folder]
    there, got, vids = collect(i, folder, name, "", films)
    allp = [x for c in got.values() for x in c]
    lead = {"made-people": "Tenders, no two", "civilian-ships": "All six at true scale", "shared": "Nebula emission"}[folder]
    hero = next((f for f, t in allp if lead.lower() in t.lower()), allp[0][0])
    save(os.path.join(OUT, there, "index.html"), page(name, f'<header class="set"><img src="Pictures/{esc(hero)}" alt=""><div><a class="back" href="../index.html">All cultures</a><h1>{esc(name)}</h1><p>{esc(story)}</p></div></header><main>{contents(got, vids)}{gallery(got, vids)}</main>', color))
    more.append(f'<a class="card" style="--light:{color}" href="{esc(there)}/index.html"><img loading="lazy" src="{esc(there)}/Thumbnails/{esc(hero)}" alt=""><b>{esc(name)}</b><i>{esc(sub)}.</i></a>')

# ---- star map
stars = sky["systems"]
lo = [min(s["xyz"][k] - s["reach_ly"] for s in stars) - 1 for k in (0, 1)]
hi = [max(s["xyz"][k] + s["reach_ly"] for s in stars) + 1 for k in (0, 1)]
K = 1000 / (hi[0] - lo[0])
X, Y = lambda x: (x - lo[0]) * K, lambda y: (hi[1] - y) * K
H = (hi[1] - lo[1]) * K
below = {"second-memory", "open-horizon", "unspoken-answer", "long-winter", "common-resolve"}
svg = f'<svg viewBox="0 0 1000 {H:.0f}" role="img" aria-label="Star map of the thirteen home systems">'
at = {s["folder"]: (X(s["xyz"][0]), Y(s["xyz"][1])) for s in stars}
for b in sky["borders"]:
    if b["between"][1] in at:
        (x1, y1), (x2, y2) = (at[f] for f in b["between"])
        svg += f'<line class="{b["kind"]}" x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}"><title>{esc(WHO[b["between"][0]])} and {esc(WHO[b["between"][1]])}: {esc(b["state"])}</title></line>'
for s in stars:
    ship, species, color, link = places[s["folder"]]
    x, y = X(s["xyz"][0]), Y(s["xyz"][1])
    dy = 26 if s["folder"] in below else -14
    svg += f'<a href="{esc(link)}" style="--light:{color}"><circle class="reach" cx="{x:.1f}" cy="{y:.1f}" r="{s["reach_ly"] * K:.1f}"/><circle class="star" cx="{x:.1f}" cy="{y:.1f}" r="5"/><text x="{x:.1f}" y="{y + dy:.1f}">{esc(species)}</text></a>'
svg += f'<g class="ex"><path d="M{X(0) - 5:.1f} {Y(0):.1f}h10M{X(0):.1f} {Y(0) - 5:.1f}v10"/><text x="{X(0):.1f}" y="{Y(0) + 18:.1f}">The Exchange</text></g></svg>'

d = os.path.join(OUT, "Shared")
os.makedirs(d, exist_ok=True)
for src, name in (("people-kits.md", "People kits.md"), ("shared/ground/README.md", "World shader recipe.md"), ("star-map.json", "Star map.json")):
    shutil.copyfile(os.path.join(P, src), os.path.join(d, name))
    wanted.add(os.path.join(d, name))
notes = "".join(f"<section><h2>{esc(t)}</h2><ul>" + "".join(f"<li>{n}</li>" for n in l) + "</ul></section>" for t, l in NOTES)
save(os.path.join(OUT, "engineer-notes.html"), page("Notes for engineers", f'<header class="plain"><a class="back" href="index.html">All cultures</a><h1>Notes for engineers</h1><p>What to know before loading the models, including what is still rough.</p></header><main class="notes">{notes}</main>'))
high = os.path.join(OUT, "Highlights.mp4")
wanted.add(high)
save(MARK, page("Starship Universe Showcase", f'''<header class="top"><h1>Thirteen cultures, one sky</h1><p>Ships, people, worlds and the things they carry, made to share one game. Some of them are allies, some trade, and some are at war. Pick a star to visit its people.</p></header>
<main><div class="map">{svg}</div>
<p class="key"><span class="ally">Allies</span><span class="trade">Trade</span><span class="rival">Rivals</span><span class="conflict">In conflict</span></p>
{'<section><h2>Highlights</h2><video class="wide" controls preload="metadata" src="Highlights.mp4#t=2"></video></section>' if os.path.exists(high) else ''}
<section><h2>The cultures</h2><div class="cards">{''.join(cards)}</div></section>
{relations()}
<section><h2>Shared by everyone</h2><div class="cards">{''.join(more)}</div></section>
<section class="foot"><h2>Building the game</h2><p>{count[0]} pictures and {count[1]} films are here, sorted into one folder per culture. <a href="engineer-notes.html">Read the notes for engineers</a> before loading any models.</p></section></main>'''))
with ThreadPoolExecutor(6) as ex:
    list(ex.map(convert, jobs))
LIST = os.path.join(HERE, "made.json")          # what earlier runs made: only those files are ever cleared away
before = json.load(open(LIST, encoding="utf-8")) if os.path.exists(LIST) else []
mine = {os.path.relpath(f, OUT) for f in wanted}
stale = [f for f in before if f not in mine and os.path.exists(os.path.join(OUT, f))]
for f in stale:
    os.remove(os.path.join(OUT, f))
json.dump(sorted(mine), open(LIST, "w", encoding="utf-8"), indent=0)
size = sum(os.path.getsize(os.path.join(a, f)) for a, _, fs in os.walk(OUT) for f in fs) / 1e6
print(f"SHOWCASE OK {count[0]} pictures, {count[1]} films, {size:.0f} MB, removed {len(stale)} old files, {OUT}")
