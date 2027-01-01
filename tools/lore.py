"""The history and people of the worlds: what catalog.py checks about them beyond the schemas, and the years it fills in.

An event that matters to more than one world is an entry of the kind "event", and its year is written only there. A world points to it with {"event": id, "what": ...}
and says what it meant there. What happened on one world alone has its own years_ago. In catalog.json every line of a history has years_ago.
"""
import re

KEY_WORDS = 2                                            # this many telling words of a secret in one lore are a leak. Words count by their first five letters
PLAIN = {"wheth", "hasn", "needs", "need", "prese"}        # rare in the catalog, but they tell nothing (first five letters)
RARE = 12                                                # a word that so few entries use tells something


def finish(lore, entries):
    """Lore as the game reads it: each year filled in, oldest first as written."""
    rows = []
    for h in lore["history"]:
        ev = entries.get(h.get("event"), {}).get("values", {})
        rows.append({"years_ago": ev.get("years_ago", h.get("years_ago")), **{k: x for k, x in h.items() if k in ("event", "what")}})
    return {**lore, "history": rows}


def words(text):
    return {w[:5] for w in re.findall(r"[a-z]{4,}", re.sub(r"\{\w+\}", " ", text).lower())}


def strings(x):
    return [x] if isinstance(x, str) else [t for v in (x.values() if isinstance(x, dict) else x if isinstance(x, list) else []) for t in strings(v)]


def check(entries):
    """What is wrong, as pairs of an id and a sentence."""
    events = {i: e for i, e in entries.items() if e.get("kind") == "event"}
    year = {i: e.get("values", {}).get("years_ago", 0) for i, e in events.items()}
    first = {c: i for i, e in events.items() if (c := e.get("values", {}).get("first_flight_of"))}
    homes = {e["values"].get("home"): i for i, e in entries.items() if e.get("kind") == "culture"}
    used = {}
    for i, e in events.items():
        for a in e.get("values", {}).get("after", []):
            if a not in events:
                yield i, f"comes after {a!r}, which is no event"
            elif year[a] < year[i]:
                yield i, f"was {year[i]} years ago, so it can't come after {a}, {year[a]} years ago"
        for c in e.get("values", {}).get("peoples", []):
            if entries.get(c, {}).get("kind") != "culture":
                yield i, f"peoples names {c!r}, which is no culture"

    seen = {}                                            # in how many entries each word stands, without the secrets
    public = {}
    for i, e in entries.items():
        public[i] = set().union(*map(words, strings({k: x for k, x in e.items() if k not in ("secret", "lore")})), set())
        for w in public[i]:
            seen[w] = seen.get(w, 0) + 1
    for i, e in entries.items():
        if e.get("kind") != "world" or not isinstance(e.get("lore"), dict):
            continue
        lore, last = e["lore"], None
        for n, h in enumerate(lore.get("history", [])):
            ev = h.get("event")
            if (ev is None) == ("years_ago" not in h):
                yield i, f"history[{n}] needs either an event or years_ago, and not both"
                continue
            if ev is not None and ev not in events:
                yield i, f"history[{n}] points to {ev!r}, which is no event"
                continue
            used.setdefault(ev, set()).add(i)
            y = year[ev] if ev else h["years_ago"]
            if last is not None and (y is None or y > last):
                yield i, f"history[{n}] is out of order. Write the oldest first, and one without a year before all others"
            last = y if y is not None else last
            start = first.get(e["culture"])
            if y is not None and i not in homes and not h.get("before_ships"):
                if not start:
                    yield i, f"has a history, but no event says when {e['culture']} first flew (first_flight_of)"
                elif y > year[start]:
                    yield i, f"history[{n}] is {y} years ago, before its people had ships ({year[start]}). If that is meant, add \"before_ships\": true"
        people = lore.get("people", {})
        many, who = people.get("living_there", 0), people.get("who", [])
        if bool(many) != bool(who):
            yield i, "says that people live there but not who, or the other way round"
        for c in who:
            if entries.get(c, {}).get("kind") != "culture":
                yield i, f"lore.people.who names {c!r}, which is no culture"
        if i in homes and homes[i] not in who:
            yield i, f"is the home of {homes[i]}, but they don't live there"
        cities = [x for x in entries.values() if x.get("kind") == "capital" and x["values"].get("world") == i]
        if sum(c["values"]["people"] for c in cities) > many:
            yield i, f"has {many} people, fewer than its capital"
        for c in cities:
            if c["culture"] not in who:
                yield i, f"holds the capital of {c['culture']}, but they don't live there"
        told = words(" ".join(strings({k: x for k, x in lore.items() if k != "people"}) + [people.get("how", "")]))
        for s in [x for x in entries.values() if x.get("kind") == "point_of_interest" and x["values"].get("world") == i]:
            key = {w for w in words(s.get("secret", "")) - public[i] - public[s["id"]] - PLAIN if seen.get(w, 0) <= RARE} & told
            if len(key) >= KEY_WORDS:
                yield i, f"its lore may give away the secret of {s['id']}: {', '.join(sorted(key))}"
    for i in events:
        if not used.get(i) and not events[i]["values"].get("first_flight_of"):
            yield i, "is an event that no world's history points to"
