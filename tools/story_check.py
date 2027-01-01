"""Checks what a schema can't see in quests, dialogues, scenes, characters and facts, and gives every line of text its own id.

catalog.py calls check() and lines(). Nobody can get stuck: every node can be reached, every conversation can end, every choice has an answer that is always
open, and every step of a quest can be finished with what the player can do by then.
"""
import json
import os

import performance

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KINDS = ("quest", "dialogue", "scene", "character", "fact", "thing", "battle")
ASKS = ("all", "any", "not", "fact", "trust", "in_room", "at", "used", "watch", "speaks_to", "talked", "has", "quest", "did", "supply", "trade_with", "ship", "ordered")
CHANGES = ("set", "add", "trust", "give", "take", "start", "appear", "leave", "supply", "trade_with", "pass_hours", "pass_until", "damage")
SUPPLY, TRADE = ("none", "short", "enough", "plenty"), ("open", "strained", "closed")
SHOWS = {"shield": ("whole", "worn", "down"), "hull": ("whole", "hurt", "failing"), "near": ("inside", "close", "away")}         # how a ship is in a battle. The numbers behind the words are the engine's
ENDS = {"left", "nothing_done", "lost"}                                 # every battle can end like this, and the story goes on
SHIPS = ("starship", "shuttlecraft", "station", "civilian_ship")
PLACES = ("world", "system", "station", "capital", "point_of_interest", "derelict", "anomaly", "nebula", "starship", "shuttlecraft", "civilian_ship")
DEEDS = {"attacked": SHIPS + ("character", "satellite"), "destroyed": SHIPS + ("satellite",), "killed": ("character",), "stunned": ("character",), "spared": SHIPS + ("character",),
         "rescued": SHIPS + ("character",), "left_behind": SHIPS + ("character",), "visited": PLACES, "landed_on": ("world", "capital", "point_of_interest"),
         "searched": PLACES, "scanned": PLACES + ("character", "satellite", "debris", "asteroid"), "hours_with": ("character",), "hours_at": PLACES + ("room",),
         "traded_with": ("character", "station", "civilian_ship"), "mined_at": PLACES + ("asteroid",),
         "brought_to": PLACES + ("character",), "stole_from": ("character",) + SHIPS, "sent": ("character",), "nights_under_way": ("starship",)}   # what each can be done to, besides a culture
QUESTIONS = ("done_when", "starts_when", "needs", "when", "not", "all", "any", "way_out", "there_when", "noticed_when", "echo_of")
NEEDS = {"stand_at": "spot", "cue": "cue", "play": "clip", "open": "clip", "say": "line", "effect": "effect", "change": "does"}


def conditions(c):
    """A condition and all inside it."""
    yield c
    for x in c.get("all", []) + c.get("any", []) + ([c["not"]] if "not" in c else []):
        yield from conditions(x)


def walk(x):
    """Every object inside an entry, with the key it stands under."""
    if isinstance(x, dict):
        for k, v in x.items():
            for o in v if isinstance(v, list) else [v]:
                if isinstance(o, dict):
                    if k == "nodes":                                   # its keys are names of nodes, which may be any word
                        for n in o.values():
                            yield "node", n
                            yield from walk(n)
                    else:
                        yield k, o
                        yield from walk(o)


def fits(f, v):
    t = f["values"]["type"]
    return isinstance(v, bool) if t == "yes_no" else isinstance(v, (int, float)) and not isinstance(v, bool) if t == "number" else v in f["values"].get("choices", [])


def check(entries, built, problem, note, only=None):
    """built has the clips and markers of models; it may be empty. only: ids of examples, which are checked alone and needn't be part of a story."""
    mine = {i: e for i, e in entries.items() if e.get("kind") in KINDS and (only is None or i in only)}
    kind = lambda i: entries.get(i, {}).get("kind")
    plans, files = {}, {}

    def rooms(place):
        if place not in plans:
            p = (built.get(place, {}).get("files") or {}).get("layout")
            try:
                with open(os.path.join(ROOT, p), encoding="utf-8") as f:
                    d = json.load(f)
                plans[place] = {r["id"]: r["kind"] for r in d["rooms"]} | {c["id"]: c["kind"] for c in d.get("connectors", [])}
            except (OSError, ValueError, KeyError, TypeError):
                plans[place] = None
        return plans[place]

    def sections(ship):
        try:
            with open(os.path.join(ROOT, built[ship]["files"]["sections_data"]), encoding="utf-8") as f:
                return json.load(f)["sections"]
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def spot(i, e, s):
        place = e["values"].get("place")
        known = rooms(place) if place else None
        if known is not None and s["room"] not in known:
            problem(i, f"{place} has no {s['room']}")
        elif known is not None and "marker" in s:
            room = next((b for b in built.values() if b["kind"] == "room" and b["values"].get("place") == place and b["values"].get("room") == ROOM_KIND.get(known[s["room"]], known[s["room"]])), None)
            if not room or not room.get("markers"):
                note(f"{i}: {s['room']} has no finished model yet, so {s['marker']} isn't checked")
            elif s["marker"] not in room["markers"]:
                problem(i, f"{s['room']} has no marker {s['marker']}")

    def state(i, what, o, value):
        """How well a place is supplied with something, or how a culture trades with the player."""
        if value not in (SUPPLY if what == "supply" else TRADE):
            problem(i, f"{what} can't be {value!r}")
        if what == "supply" and (kind(o["supply"]) not in ("good", "material") or kind(o.get("in")) not in PLACES):
            problem(i, f"supply needs a good or material, and a place: {o['supply']} in {o.get('in')}")
        if what == "trade_with" and kind(o["trade_with"]) != "culture":
            problem(i, f"trade_with {o['trade_with']}, which is no culture")

    def clip(i, who, name):
        person = entries.get(who, {}).get("values", {}).get("person")
        have = built.get(person, {}).get("clips")
        if have and name not in have:
            problem(i, f"{who} has no clip {name}")

    done, read, started = {}, set(), set()
    for i, e in mine.items():
        v = e["values"]
        if e["kind"] == "fact":
            if not fits(e, v["start"]) or (v["type"] == "choice") != ("choices" in v):
                problem(i, "its start must fit its type, and only a choice has choices")
            continue
        if e["kind"] == "character":
            if kind(v["person"]) != "person":
                problem(i, f"person is {v['person']!r}, which is no person")
            if "room" in v:
                spot(i, e, {"room": v["room"]})
        elif "room" in v:
            spot(i, e, {"room": v["room"]})
        if e["kind"] in ("dialogue", "scene", "character", "quest"):
            performance.check(i, v, kind, clip, lambda m, room, i=i, e=e: spot(i, e, {"room": room or e["values"].get("room"), **({"marker": m} if m else {})}) if room or "room" in e["values"] else None, problem)
        for k, o in walk(v):
            if k in QUESTIONS:
                asks = [a for a in ASKS if a in o]
                if len(asks) != 1:
                    problem(i, f"{k} must ask exactly one thing, and asks {asks or 'nothing'}")
                    continue
                a = asks[0]
                if a == "fact":
                    f = entries.get(o["fact"], {})
                    read.add(o["fact"])
                    if f.get("kind") != "fact":
                        problem(i, f"asks for the fact {o['fact']}, which doesn't exist")
                    elif ("is" in o) == ("at_least" in o) or ("is" in o and not fits(f, o["is"])) or ("at_least" in o and f["values"]["type"] != "number"):
                        problem(i, f"asks {o['fact']} for something that it can never be")
                elif a == "trust" and (kind(o["trust"]) != "character" or "at_least" not in o):
                    problem(i, "trust needs a character and at_least")
                elif a == "quest" and (kind(o["quest"]) != "quest" or o.get("is") not in ["open", "done"] + [x["id"] for x in entries.get(o["quest"], {}).get("values", {}).get("endings", [])]):
                    problem(i, f"asks for a quest or an ending that doesn't exist: {o['quest']}")
                elif a == "did":
                    if kind(o.get("to")) not in DEEDS.get(o["did"], ()) + ("culture",):
                        problem(i, f"asks whether the player {o['did']} {o.get('to')!r}, which can't be")
                    if ("at_least" in o) == ("at_most" in o):
                        problem(i, f"did {o['did']} needs either at_least or at_most")
                    elif "days_since" in o and "at_most" in o:
                        problem(i, f"did {o['did']}: days_since asks when it last happened, so it goes with at_least")
                    if "terms" in o and o["did"] != "traded_with":
                        problem(i, f"did {o['did']} has no terms: only traded_with has")
                    if "during" in o and kind(o["during"]) != "quest":
                        problem(i, f"during {o['during']}, which is no quest")
                elif a in ("supply", "trade_with"):
                    state(i, a, o, o.get("is"))
                elif a == "has" and o["has"] not in entries:
                    problem(i, f"asks for {o['has']}, which doesn't exist")
                elif a in ("at", "used"):
                    spot(i, e, o[a])
                elif a == "speaks_to":
                    if e["kind"] != "dialogue" or o[a] not in v["with"]:
                        problem(i, f"speaks_to {o[a]} belongs to starts_when of a dialogue that they are in")
                elif a == "talked" and kind(o[a]) != "dialogue":
                    problem(i, f"asks whether {o[a]} was held, which is no dialogue")
                elif a == "in_room":
                    spot(i, e, {"room": o[a]})
                elif a == "ship":
                    asks = [x for x in SHOWS if x in o]
                    those = [x for x in mine.values() if x["kind"] == "battle" and (x is e or e["kind"] != "battle") and o["ship"] in [s["ship"] for s in x["values"]["ships"]]]
                    if len(asks) != 1 or o.get("is") not in SHOWS[asks[0]] or not those or "near" in o and not any(o["near"] in [s["ship"] for s in x["values"]["ships"]] for x in those):
                        problem(i, f"asks the ship {o['ship']} for something that it can't be in a battle. It needs shield, hull or near, and is")
                elif a == "ordered" and not any(o[a] == x["id"] for b in mine.values() if b["kind"] == "battle" and (b is e or e["kind"] != "battle") for x in b["values"]["orders"]):
                    problem(i, f"asks for the order {o[a]}, which no battle has")
            elif k in ("does", "on_start", "on_done", "at_end"):
                what = [c for c in CHANGES if c in o]
                if len(what) != 1:
                    problem(i, f"{k} must change exactly one thing, and changes {what or 'nothing'}")
                    continue
                w = what[0]
                if w in ("set", "add"):
                    f = entries.get(o[w], {})
                    if f.get("kind") != "fact" or (w == "set" and ("to" not in o or not fits(f, o["to"]))) or (w == "add" and ("by" not in o or f["values"]["type"] != "number")):
                        problem(i, f"can't {w} {o[w]} like that")
                    done.setdefault(o[w], []).append((i, o))
                elif w == "trust" and (kind(o["trust"]) != "character" or "by" not in o):
                    problem(i, "trust needs a character and by")
                elif w in ("give", "take") and o[w] not in entries:
                    problem(i, f"{w}s {o[w]}, which doesn't exist")
                elif w in ("appear", "leave") and (kind(o[w]) not in ("character",) + SHIPS + ("container", "derelict", "satellite") or (w == "appear" and kind(o.get("at")) not in PLACES)):
                    problem(i, f"{o[w]} can't {w} like that")
                elif w in ("supply", "trade_with"):
                    state(i, w, o, o.get("to"))
                elif w == "pass_hours" and (("with" in o and kind(o["with"]) != "character") or ("at" in o and kind(o["at"]) not in DEEDS["hours_at"])):
                    problem(i, "pass_hours goes with a character, and at a place or room")
                elif w == "start":
                    started.add(o["start"])
                    if kind(o["start"]) not in ("dialogue", "scene", "quest", "battle"):
                        problem(i, f"starts {o['start']}, which is no dialogue, scene, quest or battle")
                elif w == "damage":
                    parts = sections(o["damage"])
                    if parts is None:
                        problem(i, f"damages {o['damage']}, which has no list of sections")
                    elif o.get("part") not in parts:
                        problem(i, f"{o['damage']} has no section {o.get('part')}")
                    elif set(o.get("rooms", [])) - set(parts[o["part"]].get("rooms", [])):
                        problem(i, f"{o['part']} of {o['damage']} doesn't hold all of these rooms: {', '.join(o['rooms'])}")
            elif k == "where":
                spot(i, e, o)
        if "because" not in v and "starts_when" in v and any("did" in c for c in conditions(v["starts_when"])):
            problem(i, "begins because of a deed, so because must say how it led here and who knew")
        for k, o in [("the entry", v)] + list(walk(v)):
            for name in ("does", "on_start", "on_done", "at_end"):
                both = [x["start"] for x in o.get(name, []) if isinstance(x, dict) and kind(x.get("start")) in ("dialogue", "scene")] if isinstance(o.get(name), list) else []
                if len(both) > 1:
                    problem(i, f"starts {' and '.join(both)} at the same moment. Let the end of the first start the second")
        for p in v.get("with", []) + v.get("cast", []) + [n["who"] for n in v.get("nodes", {}).values()] + ([v["giver"]] if "giver" in v else []):
            if kind(p) != "character":
                problem(i, f"names {p}, who is no character")
        for p in v.get("by_voice", []):
            if p not in v.get("with", v.get("cast", [])):
                problem(i, f"by_voice names {p}, who doesn't speak here")
        if e["kind"] == "thing":
            uses = [u["id"] for u in v.get("uses", [])]
            if len(set(uses)) < len(uses) or "when" in v["looks"][-1] or any("when" not in x for x in v["looks"][:-1]):
                problem(i, "each use has an id of its own, and the last look, and only that, has no when")
            if "room" not in v and not v.get("carried"):
                problem(i, "has neither a room nor is it carried")
            if "marker" in v:
                spot(i, e, {"room": v["room"], "marker": v["marker"]})
        if e["kind"] == "dialogue":
            talk(i, v, problem, clip, kind)
        elif e["kind"] == "battle":
            fight(i, v, problem, kind, started)
        elif e["kind"] == "scene":
            for n, a in enumerate(v["acts"], 1):
                need, who = NEEDS.get(a["do"]), a.get("who")
                if need and need not in a:
                    problem(i, f"act {n}: {a['do']} needs {need}")
                if who and who != "player" and who not in v["cast"]:
                    problem(i, f"{who} acts, but isn't in the cast")
                if a["do"] in ("stand_at", "say") and not who or a["do"] == "say" and who == "player":
                    problem(i, f"act {n}: {a['do']} needs who, and nobody speaks for the player")
                if "spot" in a:
                    spot(i, e, a["spot"])
                if "effect" in a and kind(a["effect"]) != "effect":
                    problem(i, f"shows {a['effect']}, which is no effect")
    for i, e in mine.items() if only is None else ():
        if e["kind"] == "fact" and i not in read:
            problem(i, "nothing ever asks for it, so it changes nothing")
        if e["kind"] in ("dialogue", "scene", "quest", "battle") and i not in started and "starts_when" not in e["values"]:
            problem(i, "nothing starts it")
        if e["kind"] == "quest":
            held(i, e, entries, mine, kind, problem)
            finish(i, e, entries, mine, problem)


PACE = {"crossing": ["holds"], "voyage": [], "detour": [], "encounter": ["meets", "if_passed"], "bond": ["bond"], "mystery": ["noticed_when"], "echo": ["echo_of", "because"]}


def held(i, e, entries, mine, kind, problem):
    """What a quest owes the player because of its kind: a threshold before it holds them, a way out, and a place to rest at every step that doesn't."""
    v = e["values"]
    for k in PACE[v["story"]]:
        if k not in v:
            problem(i, f"a story of the kind {v['story']} needs {k}")
    for k in ("holds", "meets", "if_passed", "bond", "noticed_when", "echo_of"):
        if k in v and k not in PACE[v["story"]]:
            problem(i, f"{k} doesn't belong to the kind {v['story']}")
    deeds = [d for x in mine.values() for n in list(x["values"].get("nodes", {}).values()) + [{"answers": x["values"].get("uses", []) + x["values"].get("orders", [])}] for a in n.get("answers", []) if "needs" not in a for d in a.get("does", [])]
    steps = [] if "holds" not in v else [("the quest", v, {"any": [s["done_when"] for s in v["steps"] if "ends" in s]})]
    if v["story"] == "crossing" and "minutes" not in v.get("holds", {"minutes": 1}):
        problem(i, "a crossing says in minutes roughly how long it holds the player")
    for s in v["steps"]:
        if "holds" in s:
            steps.append((f"the step {s['id']}", s, s["done_when"]))
        elif "holds" not in v:
            if "away" not in s or v["story"] in ("voyage", "detour") and "back" not in s:
                problem(i, f"the step {s['id']} holds nobody, so it needs away" + (", and back" if v["story"] in ("voyage", "detour") else ""))
            for c in conditions(s["done_when"]):                       # what could be gone when the player returns
                for o, x in mine.items():
                    for k, d in walk(x["values"]):
                        if k in ("does", "on_start", "on_done", "at_end") and o != i and ("has" in c and d.get("take") == c["has"] or "did" in c and d.get("leave") == c["to"]):
                            problem(i, f"the step {s['id']} asks for {c.get('has', c.get('to'))}, which {o} can take away while the player is elsewhere")
    for name, s, done in steps:
        o, _, n = s["holds"]["threshold"].partition(".")
        x = mine.get(o, {}).get("values", {})
        if n not in x.get("nodes", {}) and n not in [a["id"] for a in x.get("acts", []) if "line" in a]:
            problem(i, f"{name}: its threshold {s['holds']['threshold']} is no spoken line")
        out = s["holds"]["way_out"]
        if not any(c == out for c in conditions(done)):
            problem(i, f"{name}: its way_out must be one of the things that finish it")
        elif "fact" in out and not any(d.get("set") == out["fact"] and d.get("to") == out.get("is") for d in deeds):
            problem(i, f"{name}: nothing that can always be done brings about its way_out")
    if "meets" in v and kind(v["meets"]) not in ("dialogue", "scene"):
        problem(i, f"meets the player with {v['meets']}, which is no dialogue or scene")
    if "if_passed" in v and v["if_passed"] not in [x["id"] for x in v["endings"]]:
        problem(i, f"if_passed names {v['if_passed']}, which is no ending of it")
    if "bond" in v and not any(d.get("with") == v["bond"] for x in mine.values() for k, d in walk(x["values"]) if "pass_hours" in d):
        problem(i, f"no hours are ever spent with {v['bond']}, so this bond can't move")
    if v["story"] == "mystery" and "giver" in v:
        problem(i, "a mystery has no giver: it exists because the player looked")


ROOM_KIND = {"engine": "engine_room", "medical": "medical_bay"}         # the floor plan's word: the catalog's word


def fight(i, v, problem, kind, started):
    """A battle: everybody has something that makes them stop, and there is always a way out."""
    ships = [s["ship"] for s in v["ships"]]
    for s in ships:
        if kind(s) not in SHIPS:
            problem(i, f"{s} fights, and is no ship")
    for name in ("orders", "turns", "ends"):
        ids = [x["id"] for x in v.get(name, [])]
        if len(set(ids)) < len(ids):
            problem(i, f"two of its {name} have the same id")
    for o in v["orders"]:
        if kind(o["to"]) != "character":
            problem(i, f"the order {o['id']} goes to {o['to']}, who is no character")
        if "of" in o and o["of"] not in ships or "part" in o and o["verb"] != "aim_at" or o["verb"] in ("stand_between", "follow", "tow", "aim_at") and "of" not in o:
            problem(i, f"the order {o['id']}: of names a ship of this battle, and part belongs to aim_at")
    if not any(o["verb"] == "break_off" and "needs" not in o for o in v["orders"]):
        problem(i, "has no order to break off that can always be given")
    for c in v["calls"]:
        if kind(c["who"]) != "character" or "of" in c and c["of"] not in ships:
            problem(i, f"the calls for {c['when']} name somebody or a ship that isn't there")
        for x in c["lines"]:
            if len(x.split()) > 7:
                problem(i, f"a call has more than seven words: {x}")
    for t in v.get("turns", []):
        started.add(t["start"])
        if kind(t["start"]) != "dialogue":
            problem(i, f"turns into {t['start']}, which is no dialogue")
    if ENDS - {x["how"] for x in v["ends"]}:
        problem(i, f"lacks an end for {', '.join(sorted(ENDS - {x['how'] for x in v['ends']}))}: the story goes on after each of them")


def talk(i, v, problem, clip, kind):
    nodes, out = v["nodes"], {}
    for n, x in nodes.items():
        out[n] = [a.get("next") for a in x["answers"]] if "answers" in x else [x.get("next")] + [b["next"] for b in x.get("branches", [])]
        if "answers_of" in x:
            out[n] = [None, x["answers_of"]]
            if "answers" in x or "next" in x or "answers" not in nodes.get(x["answers_of"], {}):
                problem(i, f"{n} offers the answers of {x['answers_of']}, which has none, or also has its own way on")
        if "answers" in x and ("next" in x or "branches" in x) or "branches" in x and "next" not in x:
            problem(i, f"{n} has both answers and next, or branches without a next")
        if "answers" in x and all("needs" in a for a in x["answers"]):
            problem(i, f"{n}: every answer needs something, so a player may have none")
        around = x.get("meanwhile", [])
        if around and "answers" not in x:
            problem(i, f"{n} has meanwhile, but nothing to decide")
        if around and sum(not a.get("once") for a in around) < 6:
            problem(i, f"{n}: fewer than six things in meanwhile may come again, so a player would hear the loop")
        for a in around:
            need = NEEDS[a["do"]]
            if need not in a or (a["do"] != "effect") != ("who" in a):
                problem(i, f"{n}: {a['do']} in meanwhile needs {need}" + ("" if a["do"] == "effect" else " and who"))
            elif a["do"] == "say" and len(a["line"].split()) > 7:
                problem(i, f"{n}: a call in meanwhile has more than seven words: {a['line']}")
            elif a["do"] == "play":
                clip(i, a["who"], a["clip"])
            elif a["do"] == "effect" and kind(a["effect"]) != "effect":
                problem(i, f"{n} shows {a['effect']}, which is no effect")
            if "who" in a and kind(a["who"]) != "character":
                problem(i, f"{n} names {a['who']}, who is no character")
        for m in out[n]:
            if m and m not in nodes:
                problem(i, f"{n} leads to {m}, which doesn't exist")
    if v["first"] not in nodes:
        problem(i, f"begins with {v['first']}, which doesn't exist")
        return
    seen, todo = set(), [v["first"]] + [b["next"] for b in v.get("begins", [])]
    while todo:
        n = todo.pop()
        if n in nodes and n not in seen:
            seen.add(n)
            todo += [m for m in out[n] if m]
    for n in nodes.keys() - seen:
        problem(i, f"nobody ever gets to {n}")
    ends = {n for n in nodes if None in out[n]}
    while (more := {n for n in nodes if n not in ends and any(m in ends for m in out[n])}):
        ends |= more
    for n in seen - ends:
        problem(i, f"whoever gets to {n} can never leave")


def finish(i, e, entries, mine, problem):
    """Plays a quest in the most willing way: everything that a player could have done by a step counts as done."""
    steps, ends = {s["id"]: s for s in e["values"]["steps"]}, {x["id"] for x in e["values"]["endings"]}
    facts = {k: {json.dumps(x["values"]["start"])} for k, x in mine.items() if x["kind"] == "fact"}
    open_, grows, has = set(), set(), set()

    def can(c):
        if "all" in c:
            return all(can(x) for x in c["all"])
        if "any" in c:
            return any(can(x) for x in c["any"])
        if "fact" in c:
            f = entries[c["fact"]] if c["fact"] in entries else None
            return bool(f) and (json.dumps(c["is"]) in facts[c["fact"]] if "is" in c else c["fact"] in grows or any(json.loads(x) >= c["at_least"] for x in facts[c["fact"]]))
        if "has" in c:
            return c["has"] in has
        return True                                                    # a place, a deed, trust or the other quest: possible in itself

    def do(effects):
        for x in effects:
            if "set" in x and x["set"] in facts:
                facts[x["set"]].add(json.dumps(x["to"]))
            if "add" in x:
                grows.add(x["add"])
            if "give" in x:
                has.add(x["give"])
            if "start" in x:
                begin(x["start"])

    def handle():
        for x in mine.values():
            for u in x["values"].get("uses", []) if x["kind"] == "thing" and can(x["values"].get("there_when", {"all": []})) else ():
                if can(u.get("needs", {"all": []})):
                    do(u.get("does", []))

    def size():
        return len(open_), len(grows), len(has), sum(map(len, facts.values()))

    def begin(k):
        if k in open_ or k not in mine:
            return
        open_.add(k)
        v = mine[k]["values"]
        if mine[k]["kind"] == "dialogue":
            for n in v["nodes"].values():
                do(n.get("does", []))
                for a in n.get("answers", []):
                    do(a.get("does", []))
        elif mine[k]["kind"] == "battle":
            for x in v["orders"] + v["ends"]:
                do(x.get("does", []))
            for x in v.get("turns", []):
                begin(x["start"])
        elif mine[k]["kind"] == "scene":
            do([a["does"] for a in v["acts"] if "does" in a] + v.get("at_end", []))

    def settle():
        while True:
            before = size()
            handle()
            for k, x in mine.items():
                if x["kind"] in ("dialogue", "scene") and "starts_when" in x["values"] and can(x["values"]["starts_when"]):
                    begin(k)
            if size() == before:
                return
    todo, seen, reached = [e["values"]["steps"][0]["id"]], set(), {e["values"].get("if_passed")} - {None}
    settle()
    while todo:
        n = todo.pop(0)
        if n in seen:
            continue
        seen.add(n)
        if n not in steps:
            problem(i, f"leads to the step {n}, which doesn't exist")
            continue
        s = steps[n]
        do(s.get("on_start", []))
        settle()
        if not can(s["done_when"]):
            problem(i, f"the step {n} can't be finished: nothing that the player can do by then makes it true")
            continue
        for o in s.get("optional", []):
            if not can(o["done_when"]):
                problem(i, f"an optional task in the step {n} can't be finished: {o['goal']}")
        do(s.get("on_done", []))
        for x in ([s["ends"]] if "ends" in s else []) + [b["ends"] for b in s.get("branches", []) if "ends" in b]:
            reached.add(x)
            if x not in ends:
                problem(i, f"the step {n} leads to the ending {x}, which doesn't exist")
        on = [b["next"] for b in s.get("branches", []) if "next" in b] + ([s["next"]] if "next" in s else [])
        if ("next" in s) == ("ends" in s) or any(("next" in b) == ("ends" in b) for b in s.get("branches", [])):
            problem(i, f"the step {n} needs either a next (also beside branches) or an ending")
        todo += on
    for n in steps.keys() - seen:
        problem(i, f"nobody ever gets to the step {n}")
    for n in ends - reached:
        problem(i, f"nobody ever gets to the ending {n}")


def remembered(built):
    """Which answers and deeds another story asks about later. Only these get the sign that something was noted, so the sign is never a lie.

    Writes `noted` into each answer of a dialogue, and returns the deeds that count."""
    asked, deeds = {}, {}                                                              # what is asked for: by which entries
    for i, e in built.items():
        for k, o in walk(e["values"]) if e["kind"] in KINDS else ():
            if k in QUESTIONS:
                for a in ("fact", "trust", "has", "quest", "supply", "trade_with"):
                    if a in o:
                        asked.setdefault((a, o[a]), set()).add(i)
                if "did" in o:
                    deeds.setdefault((o["did"], o["to"]), set()).add(i)
    same = {"set": "fact", "add": "fact", "give": "has", "take": "has", "start": "quest"}
    for i, e in built.items():
        if e["kind"] not in ("dialogue", "thing"):
            continue
        nodes = e["values"].get("nodes", {})
        for x in [*nodes.values(), {"answers": e["values"].get("uses", [])}]:
            for a in x.get("answers", []):
                does, n, seen = list(a.get("does", [])), a.get("next"), set()
                todo = [n]
                while todo:                                                            # what follows by itself, up to the next answer
                    n = todo.pop()
                    if n in nodes and n not in seen:
                        seen.add(n)
                        does += nodes[n].get("does", [])
                        todo += [] if "answers" in nodes[n] else [nodes[n].get("next")] + [b["next"] for b in nodes[n].get("branches", [])]
                does = [d for d in does if not built.get(d.get("set", d.get("add")), {"values": {}})["values"].get("silent")]
                a["noted"] = any(k in ("appear", "leave") or k == "pass_hours" and ("hours_with", d.get("with")) in deeds or asked.get((same.get(k, k), d[k]), set()) - {i}
                                 for d in does for k in d if k in CHANGES)
    return [{"did": d, "to": t} for d, t in sorted(deeds)]


def lines(built):
    """Every text of the story that a player reads or hears: id of the line, who says it, the words. For translators and voices."""
    out = {}
    for i, e in built.items():
        v, k = e["values"], e["kind"]
        if k == "dialogue":
            for n, x in v["nodes"].items():
                out[f"{i}.{n}"] = {"who": x["who"], "text": x["line"], "spoken": True, **({"marked": x["marked"]} if "marked" in x else {})}
                for m, a in enumerate(x.get("meanwhile", []), 1):
                    if a["do"] == "say":
                        out[f"{i}.{n}.meanwhile_{m}"] = {"who": a["who"], "text": a["line"], "spoken": True}
                for m, a in enumerate(x.get("answers", []), 1):
                    out[f"{i}.{n}.answer_{m}"] = {"who": "player", "text": a["text"], "spoken": False}
                    if "note" in a:
                        out[f"{i}.{n}.answer_{m}.note"] = {"who": "player", "text": a["note"], "spoken": False}
                    if "means" in a:
                        out[f"{i}.{n}.answer_{m}.means"] = {"who": None, "text": a["means"], "spoken": False}
        elif k == "scene":
            for a in v["acts"]:
                if a["do"] == "say":
                    out[f"{i}.{a['id']}"] = {"who": a["who"], "text": a["line"], "spoken": True, **({"marked": a["marked"]} if "marked" in a else {})}
        elif k == "battle":
            for o in v["orders"]:
                for key in ("text", "means", "note"):
                    if key in o:
                        out[f"{i}.{o['id']}" + ("" if key == "text" else f".{key}")] = {"who": None if key == "means" else "player", "text": o[key], "spoken": False}
                if "objects" in o:
                    out[f"{i}.{o['id']}.objects"] = {"who": o["to"], "text": o["objects"]["line"], "spoken": True}
            for m, c in enumerate(v["calls"], 1):
                for n, x in enumerate(c["lines"], 1):
                    out[f"{i}.call_{m}_{n}"] = {"who": c["who"], "text": x, "spoken": True}
            for x in v["ends"]:
                out[f"{i}.ending.{x['id']}"] = {"who": None, "text": x["text"], "spoken": False}
        elif k == "thing":
            for m, x in enumerate(v["looks"], 1):
                for key in ("shows", "reads"):
                    if key in x:
                        out[f"{i}.look_{m}.{key}"] = {"who": None, "text": x[key], "spoken": False}
            for u in v.get("uses", []):
                for key in ("text", "means", "shows", "note"):
                    if key in u:
                        out[f"{i}.{u['id']}.{key}"] = {"who": "player" if key in ("text", "note") else None, "text": u[key], "spoken": False}
        elif k == "quest":
            for s in v["steps"]:
                for key in ("goal", "hint"):
                    if key in s:
                        out[f"{i}.{s['id']}.{key}"] = {"who": None, "text": s[key], "spoken": False}
                if "back" in s:
                    b = s["back"]
                    out[f"{i}.{s['id']}.back"] = {"who": b["who"], "text": b["line"], "spoken": True, **({"marked": b["marked"]} if "marked" in b else {})}
                for m, o in enumerate(s.get("optional", []), 1):
                    out[f"{i}.{s['id']}.optional_{m}"] = {"who": None, "text": o["goal"], "spoken": False}
            for x in v["endings"]:
                out[f"{i}.ending.{x['id']}"] = {"who": None, "text": x["text"], "spoken": False}
    return dict(sorted(out.items()))
