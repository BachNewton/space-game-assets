"""How people are directed: checks the cues of dialogues, scenes and characters, and puts their marks into the lines.

A cue is one thing that somebody does (stories/old-form/README.md, "Directing people"). catalog.py and story_check.py call check() and ready(). What the faces are made of stands
in catalog/performance.json, and how lively each species is in the table CULTURE of tools/retarget.py, which manner() reads, so that no number is written twice.
"""
import ast
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOES = ("face", "gesture", "look", "turn_to", "walk_to", "sit", "lie", "stand", "use", "hold", "hand_over", "put_down", "pause", "voice")
PLACE = {"walk_to": ("Stand", "Interact", "Pad"), "sit": ("Seat",), "lie": ("Bed",), "use": ("Interact",)}     # which markers each goes to
MOVED_BY_ENGINE = {"Walk", "Run", "Turn_L", "Turn_R", "Sit", "Seated", "Stand_Up", "Lying", "Blink", "Mouth_Talk"}
THINGS = ("good", "material", "scanner", "tool", "ranged_weapon", "melee_weapon", "container")
WATCHES = ("day", "evening", "night")
SPECIAL = ("intent", "habit", "about")                                   # for whoever directs; never in catalog.json
MARK = re.compile(r"\[([a-z][a-z0-9_]*)\]")


def table(problem, note, last):
    """What the game gets under `performance`."""
    try:
        with open(os.path.join(ROOT, "catalog", "performance.json"), encoding="utf-8") as f:
            p = json.load(f)
    except (OSError, ValueError) as err:
        problem("performance.json", f"can't be read: {err}")
        return last
    shapes = {"blink", "smile", "frown", "brows_up", "brows_down", "brows_worried", "eyes_wide", "squint"}
    for name, e in p["expressions"].items():
        for k, x in e.items():
            if k not in shapes or not 0 < x <= 1:
                problem("performance.json", f"{name} uses {k} at {x}. Shapes are {', '.join(sorted(shapes))}, from 0 to 1")
    try:
        with open(os.path.join(ROOT, "tools", "retarget.py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        rows = next(n.value for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "CULTURE")
        p["manner"] = {ast.literal_eval(k): {x.arg: ast.literal_eval(x.value) for x in v.keywords if x.arg in ("life", "gesture")} for k, v in zip(rows.keys, rows.values)}
    except (OSError, SyntaxError, ValueError, StopIteration, AttributeError):
        p["manner"] = last.get("manner", {})
        note("CULTURE in tools/retarget.py can't be read right now, so the manner of each species stays as it was")
    return p


def marked(line, cues):
    """The line with its marks: "It is [hard]hard to say." """
    at = sorted({(line.index(c["on"]), c["mark"]) for c in cues if "on" in c and line.count(c["on"]) == 1}, reverse=True)
    for n, m in at:
        line = f"{line[:n]}[{m}]{line[n:]}"
    return line


def spoken(values):
    """Every object of an entry that has a line with cues: nodes, and acts of a scene."""
    return [n for n in values.get("nodes", {}).values()] + [a for a in values.get("acts", []) if "line" in a] + [s["back"] for s in values.get("steps", []) if "back" in s]


def ready(e):
    """An entry as the game reads it: marks in the line, and nothing that is only for whoever directs."""
    v = e["values"]
    for n in spoken(v):
        m = marked(n["line"], n.get("performance", []))
        if m != n["line"]:
            n["marked"] = m
        for c in n.get("performance", []):
            c.pop("on", None)
    for o in spoken(v) + [v] + v.get("day", []):
        for k in SPECIAL:
            o.pop(k, None)
    return e


def check(i, v, kind, clip, spot, problem):
    """v: the values of a dialogue, scene or character. kind, clip and spot come from story_check."""
    here = [i] if "person" in v else v.get("with", v.get("cast", []))

    def cues(where, rows, speaker=None, line=None, room=None, there=None):
        there, marks = there or here, {}
        for c in rows:
            does, at = [d for d in DOES if d in c], f"{where}:"
            if len(does) != 1:
                problem(i, f"{at} a cue must do exactly one thing, and does {' and '.join(does) or 'nothing'}")
                continue
            d = does[0]
            x, who = c[d], c.get("who", speaker)
            if who not in there:
                problem(i, f"{at} {d} {'needs who' if who is None else 'is for ' + who + ', who is not there'}")
                continue
            if "strength" in c and d != "face" or ("to" in c) != (d == "hand_over"):
                problem(i, f"{at} strength belongs to face, and to belongs to hand_over")
            if ("on" in c) != ("mark" in c) or "on" in c and "when" in c:
                problem(i, f"{at} on and mark go together, and never with when")
            if line is None:
                if "on" in c or "when" in c:
                    problem(i, f"{at} there is no line here, so {d} can't have on or when")
                if d in ("voice", "pause"):
                    problem(i, f"{at} {d} belongs to a line")
            elif "on" in c and "mark" in c:
                if line.count(c["on"]) != 1:
                    problem(i, f"{at} its words {c['on']!r} stand {line.count(c['on'])} times in the line, and must stand there once")
                if marks.setdefault(c["mark"], c["on"]) != c["on"]:
                    problem(i, f"{at} the mark {c['mark']} is used for two places")
            if d == "voice" and ("when" in c or who != speaker):
                problem(i, f"{at} only the speaker has a voice, while speaking")
            if d == "gesture":
                if x in MOVED_BY_ENGINE:
                    problem(i, f"{at} {x} isn't a gesture. Use walk_to, turn_to, sit, lie or stand")
                clip(i, who, x)
            if d in PLACE:
                if x.split("_")[0] not in PLACE[d]:
                    problem(i, f"{at} {d} goes to {', '.join(p + '_' for p in PLACE[d])}, and not to {x}")
                spot(x, room)
            if d in ("look", "turn_to") and x != "player" and not (d == "look" and x in ("away", "up", "down")):
                if re.match("[a-z]", x):
                    if x not in there or x == who:
                        problem(i, f"{at} {who} can't {d} {x}, who is not there" if x != who else f"{at} {who} can't {d} themself")
                else:
                    spot(x, room)
            if d in ("hold", "hand_over", "put_down") and kind(x) not in THINGS:
                problem(i, f"{at} {who} can't {d} {x}, which is nothing that a hand can hold")
            if d == "hand_over" and c.get("to", "player") != "player" and c["to"] not in there:
                problem(i, f"{at} hands something to {c['to']}, who is not there")
        return marks

    def line(where, o, there=None):
        if re.search(r"[\[\]]", o["line"]):
            problem(i, f"{where}: a line can't hold [ or ], because marks are written that way")
        if "performance" in o and "intent" not in o:
            problem(i, f"{where}: a performance needs the intent that it was read from")
        cues(where, o.get("performance", []), o.get("who"), o["line"], there=there)

    for s in v.get("steps", []):
        if "back" in s:
            if kind(s["back"]["who"]) != "character":
                problem(i, f"{s['id']}: {s['back']['who']} speaks in back, who is no character")
            line(f"{s['id']}, back", s["back"], [s["back"]["who"]])
    for p in v.get("by_voice", []):
        rows = v.get("setting", []) + [{"who": x["who"], **c} for x in spoken(v) for c in x.get("performance", []) + x.get("waiting", [])]
        if any(c.get("who") == p and "voice" not in c and "pause" not in c for c in rows):
            problem(i, f"{p} is only heard here, so only voice and pause can direct them")
    for n, x in v.get("nodes", {}).items():
        if x["who"] not in here:
            problem(i, f"{n}: {x['who']} speaks, but isn't in with")
        line(n, x)
        if "waiting" in x and "answers" not in x:
            problem(i, f"{n} has waiting, but nothing to decide")
        cues(f"{n}, waiting", x.get("waiting", []), x["who"])
    cues("setting", v.get("setting", []))
    cues("if_left", v.get("if_left", []))
    taken = {}
    for c in v.get("setting", []):
        for d in PLACE:
            if d in c and taken.setdefault(c[d], c.get("who")) != c.get("who"):
                problem(i, f"setting: {c[d]} is taken by {taken[c[d]]} already")
    if "acts" in v:
        acts(i, v, cues, line, problem)
    always = set()
    for n, x in enumerate(v.get("day", []), 1):
        for w in x.get("with", []):
            if kind(w) != "character" or w == i:
                problem(i, f"day {n}: with names {w}, who is no other character")
        cues(f"day {n}", x.get("cues", []), i, None, x.get("room"), [i] + x.get("with", []))
        if "room" in x:
            spot(None, x["room"])
        elif x.get("cues") or x.get("with"):
            problem(i, f"day {n}: without a room nobody sees them, so it has neither cues nor with")
        fits = set(x.get("watch", WATCHES))
        if fits <= always:
            problem(i, f"day {n} never comes: what stands before it fits always")
        if "when" not in x:
            always |= fits
    if "day" in v and always != set(WATCHES):
        problem(i, f"day: nothing fits always in the {' and '.join(w for w in WATCHES if w not in always)} watch. Add a last one without when")


def acts(i, v, cues, line, problem):
    """The order of a scene. Nothing in it may guess how long somebody speaks."""
    seen = set()
    for n, a in enumerate(v["acts"], 1):
        at, d = f"act {n}", a["do"]
        for k in ("with", "after"):
            if k in a and a[k] not in seen:
                problem(i, f"{at} names {a[k]}, which is no earlier act")
        if "with" in a and "after" in a:
            problem(i, f"{at} can't be both with and after another")
        if a.get("id") in seen:
            problem(i, f"{at}: the id {a['id']} is used twice")
        if "id" in a:
            seen.add(a["id"])
        if d == "say" and "id" not in a:
            problem(i, f"{at} is spoken, so it needs an id for its line")
        timed = d in ("fade_in", "fade_out", "effect") or "gesture" in a.get("cue", {})
        if "for_s" in a and not timed:
            problem(i, f"{at}: {d} takes as long as it takes, so it has no for_s")
        if "performance" in a and d != "say":
            problem(i, f"{at}: only say has a performance")
        if d == "say" and "line" in a:
            line(at, a)
        if d == "cue" and "cue" in a:
            cues(at, [a["cue"]])


def translations(lines, problem, note):
    """Every translation has the marks of its line: stories/old-form/text/<language>.json."""
    folder = os.path.join(ROOT, "stories", "old-form", "text")
    for f in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if f == "en.json" or not f.endswith(".json"):
            continue
        with open(os.path.join(folder, f), encoding="utf-8") as h:
            theirs = json.load(h).get("lines", {})
        for k, x in lines.items():
            want = sorted(MARK.findall(x.get("marked", "")))
            if k not in theirs:
                note(f"text/{f} lacks {k}")
            elif sorted(MARK.findall(theirs[k].get("marked", ""))) != want:
                problem(f"text/{f}", f"{k} needs the marks {', '.join(want) or 'of no cue'} in marked, each once")
