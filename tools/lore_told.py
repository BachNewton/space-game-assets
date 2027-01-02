"""Which lore reaches the player, and which still waits for a story. The rule is in story-guide.md, "No lore without a way to the player".

catalog.py calls check(). Nobody marks a piece of lore by hand. An entry that tells it says so, under `tells`: which piece, at which place in that entry, and how the
player meets it. Every piece that nothing tells is listed in stories/lore-waiting.md. First ideas for such pieces are in stories/lore-ideas.json.

    python tools/lore_told.py brannoc           prints every waiting piece of a people in full, for whoever plans a story
    python tools/lore_told.py brannoc oath      only those with this word
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIST, IDEAS = os.path.join(ROOT, "stories", "lore-waiting.md"), os.path.join(ROOT, "stories", "lore-ideas.json")
# kinds whose `long` says how people live or what happened. In effects, debris, asteroids, nebulae and anomalies it says what one sees; for worlds the lore stands under `lore`
LONG = ("event", "culture", "person", "character", "capital", "station", "derelict", "starship", "shuttlecraft", "civilian_ship", "satellite", "beacon", "room", "system",
        "good", "material", "currency", "market", "clothing", "spacesuit", "container", "scanner", "tool", "ranged_weapon", "melee_weapon")
THINGS = LONG[LONG.index("starship"):]                                  # one line for all of a kind in the list
NOT_LORE = {"species", "species_plural", "signature_color", "currency", "home", "opening_reputation", "language"}      # of a culture's values; language has pieces of its own
STORIES = ("quest", "dialogue", "scene", "thing", "battle")
CREW = {"open-horizon": "marowen", "still-reckoning": "oshene", "unspoken-answer": "selvane", "oathkeepers-anvil": "brannoc", "borrowed-fortune": "pellin", "compound-interest": "ombrey",
        "long-winter": "hallin", "standing-order": "stelk", "lamp-unbroken": "amarit", "second-memory": "lorune", "foregone-conclusion": "kesh", "unanimous": "joined", "common-resolve": "human"}
# headings of a crew profile that hold measures, or what anybody sees
MEASURES = re.compile(r"design|checked|^results|^bridge$|^the bridge$|complement|^who is aboard$|engine room$|medical bay$|game team|for the game|^docking|^room$", re.I)


def flat(x):
    return " ".join(flat(v) for v in (x.values() if isinstance(x, dict) else x)) if isinstance(x, (dict, list)) else str(x)


def prose(x):
    """Only the sentences, without values that are one of a few words."""
    return " ".join(prose(v) for v in x.values() if isinstance(v, dict) or " " in str(v)) if isinstance(x, dict) else str(x)


def names(at, x):
    if "own_name" in x:
        yield f"{at}.own", flat({k: v for k, v in x["own_name"].items() if k != "say"}), x["own_name"].get("name")
    for n in x.get("called_by_others", []):
        yield f"{at}.by_{n['by']}", f"{n['name']}: {n['means']}. {n['why']}", n["name"]


def profile(path):
    """The parts of a crew profile as (heading, text). A profile without headings has paragraphs that begin in bold."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    mark = r"^## (.+)$" if re.search(r"^## ", text, re.M) else r"^\*\*(.+?)\.?\*\*"
    parts = re.split(mark, text, flags=re.M)
    yield "top", re.sub(r"^# .*$", "", parts[0], flags=re.M)
    yield from zip(parts[1::2], parts[2::2])


def pieces(entries):
    """Every piece of lore: its address, the people, the words, and the name or word that has to be heard (or None)."""
    for i, e in entries.items():
        k, who, v = e["kind"], e["culture"], e.get("values", {})
        if k == "culture":
            who = i
            for f in v:
                if f not in NOT_LORE:
                    yield f"{i}:{f}", who, prose(v[f]), None
            lang = v.get("language", {})
            for n, t, w in names("name", lang):
                yield f"{i}:{n}", who, t, w
            for w in lang.get("words", []):
                yield f"{i}:word.{re.sub(r'[^a-z]+', '_', w['word'].lower()).strip('_')}", who, f"{w['word']}: {w['means']}. {w['heard']}", w["word"]
        elif k == "world" and "lore" in e:
            for h in e["lore"]["history"]:
                yield f"{i}:history.{h.get('event') or ('unknown' if h.get('years_ago') is None else h['years_ago'])}", who, h["what"], None
            yield f"{i}:people", who, e["lore"]["people"]["how"], None
            for f in ("geology", "name_origin"):
                yield f"{i}:{f}", who, e["lore"][f], None
            for n, t, w in names("name", v.get("names", {})):
                yield f"{i}:{n}", who, t, w
        if e.get("secret"):
            yield f"{i}:secret", who, e["secret"], None
        if k in LONG and e.get("long"):
            yield f"{i}:long", who, e["long"], None
    for d, who in CREW.items():
        path = f"{d}/crew-profile.md"
        for head, text in profile(os.path.join(ROOT, path)) if os.path.exists(os.path.join(ROOT, path)) else ():
            head = re.sub(r"^\d+\.\s*", "", head).strip()
            text = " ".join(t for t in text.split("\n") if not t.startswith("|")).strip()
            if not MEASURES.search(head) and len(text) > 40:
                yield f"{path}:{re.sub(r'[^a-z0-9]+', '_', head.lower()).strip('_')}", who, re.sub(r"[*`]", "", re.sub(r"\s+", " ", text)), None


def heard(e, at):
    """What can be heard or read at a place of a telling entry, or None if there is no such place."""
    v, k = e["values"], e["kind"]
    if k == "dialogue":
        n = v["nodes"].get(at)
        return n and " ".join([n["line"]] + [a["text"] for a in n.get("answers", [])])
    if k == "scene":
        a = next((a for a in v["acts"] if a.get("id") == at), None)
        return a and a.get("line", "")
    if k == "quest":
        s = next((s for s in v["steps"] if s["id"] == at), None)
        return s and flat([s["goal"], s.get("hint", "")])
    if k == "thing":
        u = next((u for u in v.get("uses", []) if u["id"] == at), v["looks"][0] if at == "look" else None)
        return u and flat([u.get("text", ""), u.get("shows", ""), u.get("reads", "")])
    if k == "battle":
        o = next((o for o in v["orders"] if o["id"] == at), None)
        return o and flat([o["text"], o.get("objects", {}).get("line", "")])
    if k == "character":
        return "" if re.fullmatch(r"day_\d+", at) and 0 < int(at[4:]) <= len(v.get("day", [])) else None


def check(entries, built, problem, note):
    """Checks every `tells`. Returns {address: "told" or "drafted"} and all pieces."""
    found, state = {}, {}
    for a, who, t, w in pieces(entries):
        if a in found:
            problem(a.split(":")[0], f"two pieces of its lore have the address {a}")
        found[a] = (who, re.sub(r"\{(\w+)\}", lambda m: entries.get(m.group(1), {}).get("name", m.group(0)), t), w)
    for i, e in entries.items():
        for t in e.get("tells", []):
            a, at = t["lore"], t["at"]
            if a not in found:
                problem(i, f"tells {a}, which is no piece of lore. python tools/lore_told.py <people> prints the addresses")
                continue
            if a.split(":")[0] == i and e["kind"] != "character":
                problem(i, f"can't tell its own lore {a}: a text about a thing is not a way to the player")
                continue
            if e["kind"] in STORIES + ("character",):
                text = heard(e, at)
                if text is None:
                    problem(i, f"tells {a} at {at}, which it doesn't have")
                    continue
                w = found[a][2]
                if w and e["kind"] != "character" and w.lower() not in text.lower():
                    problem(i, f"tells {a} at {at}, but nobody says {w} there")
                    continue
            elif at not in built.get(i, {}).get("markers", {}):
                problem(i, f"tells {a} at {at}, which is no marker of its model")
                continue
            sure = not e.get("draft") and e.get("state") == "ready"
            state[a] = "told" if sure or state.get(a) == "told" else "drafted"
    try:
        with open(IDEAS, encoding="utf-8") as f:
            ideas = json.load(f)["ideas"]
    except (OSError, ValueError, KeyError) as err:
        problem("stories/lore-ideas.json", f"can't be read: {err}")
        ideas = {}
    for a in ideas:
        if a not in found:
            problem("stories/lore-ideas.json", f"{a} is no piece of lore")
    return found, state, ideas


def short(t, n=130):
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(",;:") + " …"


def summary(found, state):
    told, draft = (sum(x == w for x in state.values()) for w in ("told", "drafted"))
    return f"Lore: {len(found)} pieces, {told} reach the player, {draft} are told in a draft, {len(found) - told - draft} wait for a story (stories/lore-waiting.md)"


def page(entries, found, state, ideas):
    """stories/lore-waiting.md."""
    kind = lambda a: entries.get(a.split(":")[0], {}).get("kind", "crew profile")
    title = lambda a: entries.get(a.split(":")[0], {}).get("name", "")
    cell = lambda t: t.replace("|", "/")
    waits = {a: x for a, x in found.items() if a not in state}
    peoples = sorted({x[0] for x in found.values()}, key=lambda c: (c == "none", c))
    out = ["# Lore that waits for a story", "", "Built by `python tools/catalog.py`, so don't edit. Nobody flags these by hand: a piece leaves the list when an entry says under `tells` where the player meets it (`catalog/README.md`, \"Lore and its way to the player\").",
           "**Each line is a promise:** it gets its quest, conversation, place or object one day. Look here before inventing anything new. It gives secrets away.", "",
           summary(found, state).split(" (")[0] + ".", "", "The list shows the beginning of each piece. `python tools/lore_told.py <people> [word]` prints them in full.", "",
           "| People | Pieces | Waiting |", "|---|---|---|"]
    out += [f"| [{c}](#{c}) | {sum(x[0] == c for x in found.values())} | {sum(x[0] == c for x in waits.values())} |" for c in peoples]
    fits = [(a, t) for a, t in ideas.items() if a in waits]
    if fits:
        out += ["", "## Where some of it might fit", "", "First ideas from `stories/lore-ideas.json`, and nothing decided.", "", "| Piece | Idea |", "|---|---|"] + [f"| `{a}` | {cell(t)} |" for a, t in fits]
    for c in peoples:
        mine = {a: x[1] for a, x in waits.items() if x[0] == c}
        if not mine:
            continue
        out += ["", f"## {c}", ""]
        group = lambda *ks: [a for a in mine if kind(a) in ks]
        for head, ks in (("The people", ("culture", "crew profile")), ("Events", ("event",)), ("Persons", ("person", "character"))):
            if rows := group(*ks):
                out += [f"**{head}**", ""] + [f"- `{a}` {cell(short(mine[a]))}" for a in rows] + [""]
        if rows := group("capital", "station", "derelict", "point_of_interest", "anomaly", "world"):
            out += ["**Places** (a world has several pieces, named here; its first one is shown)", ""]
            seen = {}
            for a in sorted(rows):
                seen.setdefault(a.split(":")[0], []).append(a.split(":")[1])
            out += [f"- `{i}` {title(i)} ({', '.join(ps)}): {cell(short(mine[f'{i}:{ps[0]}'], 110))}" for i, ps in seen.items()] + [""]
        if rows := group(*THINGS):
            out += ["**Ships, rooms and things** (each has one piece, `long`)", ""]
            for k in THINGS:
                if ids := [a.split(":")[0] for a in rows if kind(a) == k]:
                    out.append(f"- {k.replace('_', ' ')}: {', '.join(f'`{i}`' for i in ids)}")
            out.append("")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).rstrip() + "\n"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    import catalog
    everything = catalog.load_entries()
    every, done, hints = check(everything, {**everything, **catalog.read_json(catalog.OUT)["entries"]}, lambda i, t: print("PROBLEM", i, t), print)
    args = sys.argv[1:] or sys.exit(__doc__)
    for address, (people, words, _) in every.items():
        if address not in done and args[0] in (people, address.split(":")[0]) and all(w.lower() in words.lower() for w in args[1:]):
            print(f"{address}\n    {words}" + (f"\n    Idea: {hints[address]}" if address in hints else ""))
