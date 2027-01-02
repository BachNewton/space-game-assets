"""Plays the story of catalog/catalog.json in the terminal, the way an engine reads it. It shows that the data is enough, and where it isn't.

python tools/play.py                     play from the beginning. Type the number of what you do
python tools/play.py --game my.json 3    one move in a game that is kept in a file, for whoever can't type into a running program. Without a number: where things stand
python tools/play.py --all [walks]       walks through the story by itself, always the same way for the same number, and reports what is wrong
  --entries    read the story from catalog/entries, as it is written right now, and not from catalog.json
  --plain      without what people do while they speak
"""
import json
import os
import random
import sys
import textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
STORY = ("quest", "dialogue", "scene", "character", "fact", "thing", "battle")
START = {"room": "Room_Transporter", "hour": 16}                       # a new game: in the transporter room, at the beginning of the evening watch
WATCH = ("night", "day", "evening")
CALLED = {"Hallway_01": "the main street, where people live", "Hallway_02": "the long walk to the engine room", "Hallway_03": "the hall in front of the engine room", "Room_Officer_Quarters": "your quarters", "Room_Engine": "the engine room",
          "Room_Medical": "the medical bay", "Room_Transporter": "the transporter room", "Room_Bridge": "the bridge", "Room_Crew_Quarters": "the crew's quarters", "Room_Science_Lab": "the science lab", "Room_Cargo": "the hangar", "Room_Cargo_02": "the starboard hangar", "Room_Shelter": "the shelter", "Room_Shelter_Lock": "the airlock of the shelter",
          "Room_Ice_Lock": "the airlock of the ice station", "Room_Ice_Common": "the common room of the ice station"}


def load(raw):
    with open(os.path.join(ROOT, "catalog", "catalog.json"), encoding="utf-8") as f:
        es = json.load(f)["entries"]
    if raw:
        import performance
        es = {i: e for i, e in es.items() if e["kind"] not in STORY}
        for kind in STORY:
            folder = os.path.join(ROOT, "catalog", "entries", kind)
            for n in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
                with open(os.path.join(folder, n), encoding="utf-8") as f:
                    e = json.load(f)
                es[e["id"]] = e
        for i, e in es.items():
            if e["kind"] in STORY:
                es[i] = json.loads(fill(json.dumps(e, ensure_ascii=False), es))
                if e["kind"] in ("dialogue", "scene", "quest", "character", "battle"):
                    performance.ready(es[i])
    return es


def fill(text, es):
    for i in {x.split("}")[0] for x in text.split("{")[1:]}:
        if i in es:
            text = text.replace("{%s}" % i, es[i]["name"])
    return text


class Stop(Exception):
    pass


class Game:
    """What a saved game holds is in self.s, and nothing else."""

    def __init__(self, es, say, ask):
        self.es, self.say, self.ask, self.log = es, say, ask, set()
        self.of = {k: {i: e["values"] for i, e in es.items() if e["kind"] == k} for k in STORY}
        self.s = {"room": START["room"], "hour": START["hour"], "facts": {i: v["start"] for i, v in self.of["fact"].items()}, "trust": {i: v["trust"] for i, v in self.of["character"].items()},
                  "has": [], "quests": {}, "done": [], "talked": [], "used": [], "deeds": {}, "paused": {}, "notes": [], "flying": False, "away": [], "elsewhere": {}, "been": [], "battle": None, "damage": []}
        self.queue = []

    # ------------------------------------------------------------ questions and changes
    def true(self, c, speaks=None):
        s = self.s
        if "all" in c:
            return all(self.true(x, speaks) for x in c["all"])
        if "any" in c:
            return any(self.true(x, speaks) for x in c["any"])
        if "not" in c:
            return not self.true(c["not"], speaks)
        if "fact" in c:
            return s["facts"][c["fact"]] == c["is"] if "is" in c else s["facts"][c["fact"]] >= c["at_least"]
        if "trust" in c:
            return s["trust"][c["trust"]] >= c["at_least"]
        if "in_room" in c:
            return s["room"] == c["in_room"]
        if "at" in c or "used" in c:
            return s["room"] == (c.get("at") or c.get("used"))["room"]
        if "speaks_to" in c:
            return speaks == c["speaks_to"]
        if "watch" in c:
            return self.watch() in c["watch"]
        if "ordered" in c:
            return bool(s["battle"]) and c["ordered"] in s["battle"]["ordered"]
        if "ship" in c:
            b = s["battle"]
            return bool(b) and (b["near"] if "near" in c else b["shield"] if "shield" in c else b["hull"]).get(c["ship"] + (" " + c["near"] if "near" in c else ""), "away" if "near" in c else "whole") == c["is"]
        if "talked" in c:
            return c["talked"] in s["talked"]
        if "has" in c:
            return c["has"] in s["has"]
        if "quest" in c:
            q = s["quests"].get(c["quest"])
            return bool(q) and (c["is"] == "open" and "step" in q or c["is"] == "done" and "end" in q or q.get("end") == c["is"])
        if "did" in c:
            rows = s["deeds"].get(f"{c['did']} {c['to']}", [])
            if "during" in c:
                rows = [r for r in rows if c["during"] in r[2]]
            n = sum(r[1] for r in rows)
            if "at_most" in c:
                return n <= c["at_most"]
            return n >= c["at_least"] and ("days_since" not in c or bool(rows) and (s["hour"] - rows[-1][0]) / 24 >= c["days_since"])
        return False                                                   # supply and trade are left to the engine

    def deed(self, what, to, n=1):
        self.s["deeds"].setdefault(f"{what} {to}", []).append([self.s["hour"], n, [q for q, x in self.s["quests"].items() if "step" in x]])

    def change(self, effects):
        s = self.s
        for e in effects:
            if "set" in e:
                s["facts"][e["set"]] = e["to"]
            elif "add" in e:
                s["facts"][e["add"]] += e["by"]
            elif "trust" in e:
                s["trust"][e["trust"]] = max(0, min(100, s["trust"][e["trust"]] + e["by"]))
            elif "give" in e:
                s["has"].append(e["give"])
            elif "take" in e and e["take"] in s["has"]:
                s["has"].remove(e["take"])
            elif "damage" in e:
                s["damage"].append([e["damage"], e["part"]])
            elif "start" in e:
                self.queue.append(e["start"])
            elif "pass_hours" in e:
                s["hour"] += e["pass_hours"]
                for w, k in (("hours_with", "with"), ("hours_at", "at")):
                    if k in e:
                        self.deed(w, e[k], e["pass_hours"])
                self.say("time", self.clock())
            elif "appear" in e and e["appear"] in s["trust"]:
                s["elsewhere"][e["appear"]] = e["at"]
            elif "leave" in e and e["leave"] in s["trust"]:
                s["elsewhere"][e["leave"]] = "gone"
            elif "pass_until" in e:
                s["hour"] += 8 - s["hour"] % 8
                while self.watch() != e["pass_until"]:
                    s["hour"] += 8
                self.say("time", self.clock())

    def watch(self):
        return WATCH[int(s24 // 8)] if (s24 := self.s["hour"] % 24) >= 0 else None

    def clock(self):
        h = self.s["hour"]
        return f"{int(h % 24):02}:{int(h % 1 * 60):02}, day {int(h // 24) + 1}"

    # ------------------------------------------------------------ who is where
    def place(self, who):
        v = self.of["character"][who]
        at = self.s["elsewhere"].get(who, v["place"])
        if at != v["place"]:                                           # somewhere else: beside the player, once the player is there
            return self.s["room"] if self.where(self.s["room"]) == at else None
        if v["place"] != "human_ship":
            return None
        for d in v.get("day", []):
            if self.watch() in d.get("watch", WATCH) and ("when" not in d or self.true(d["when"])):
                return d.get("room")
        return v.get("room")

    def held(self):
        for i, q in self.s["quests"].items():
            if "step" in q and ("holds" in self.of["quest"][i] or "holds" in self.step(i)):
                return i
        return None

    def step(self, i):
        return next(x for x in self.of["quest"][i]["steps"] if x["id"] == self.s["quests"][i]["step"])

    # ------------------------------------------------------------ what moves by itself
    def settle(self):
        """Everything that begins or ends because of what is true now, until nothing more does."""
        while True:
            if self.queue:
                self.begin(self.queue.pop(0))
                continue
            if self.fight() or self.quests() or self.starts():
                continue
            return

    # ------------------------------------------------------------ a battle, in beats: one order is one. A game does it in real time, with its own numbers
    def fight(self):
        """Where it turns into talk, and where it ends."""
        b = self.s["battle"]
        if not b:
            return False
        v = self.of["battle"][b["id"]]
        for x in v["ends"]:
            if self.true(x["when"]):
                self.log.add(("battle", b["id"], x["id"]))
                self.say("log", x["text"])
                self.change(x.get("does", []))
                self.s["battle"] = None
                return True
        for t in v.get("turns", []):
            if t["id"] not in b["turned"] and ("when" not in t or self.true(t["when"])):
                b["turned"].append(t["id"])
                self.log.add(("turn", b["id"], t["id"]))
                self.queue.append(t["start"])
                return True
        return False

    def call(self, when, ship=None):
        b = self.s["battle"]
        ours = next(s["ship"] for s in self.of["battle"][b["id"]]["ships"] if s["side"] == "ours")
        for m, c in enumerate(self.of["battle"][b["id"]]["calls"]):
            if c["when"] == when and ("of" not in c or c["of"] == ship):
                n = b["called"].get(str(m), 0)
                b["called"][str(m)] = n + 1
                self.say("line", (self.es[c["who"]]["name"] + ("" if self.es[c["who"]]["values"]["place"] == ours else " (voice)"), c["lines"][n % len(c["lines"])], c["lines"][n % len(c["lines"])], [], c["who"]))
                return

    def beat(self, order=None):
        """What a game would work out from flight and fire, as plainly as it can be done: who stands between is hit, who isn't shielded is pulled in."""
        b = self.s["battle"]
        v = self.of["battle"][b["id"]]
        by = {s["side"]: s for s in v["ships"]}
        ours, theirs, prey = by["ours"]["ship"], by["theirs"], by["between"]["ship"]
        if order:
            b["ordered"].append(order["id"])
            b["now"], b["last"] = order["verb"], order["id"]
        far, steps = ["inside", "close", "away"], lambda x, rows: rows[min(rows.index(x) + 1, len(rows) - 1)]
        key = f"{prey} {theirs['ship']}"
        if b["now"] in ("stand_between", "tow"):
            b["beats"] += 1
            old = b["shield"].get(ours, "whole")
            if old == "down":
                b["hull"][ours] = steps(b["hull"].get(ours, "whole"), ["whole", "hurt", "failing"])
                self.call("hull_hurt", ours)
            elif b["beats"] % 2 == 0:
                b["shield"][ours] = steps(old, ["whole", "worn", "down"])
                self.call("shield_" + b["shield"][ours], ours)
            else:
                self.call("hit", ours)
        elif b["now"] == "aim_at":
            self.call("fires", ours)
        elif order and order["verb"] == "break_off":
            pass
        else:
            b["pulled"] += 1
            if b["pulled"] % 2 == 0:
                b["near"][key] = far[max(0, far.index(b["near"].get(key, "away")) - 1)]
                self.call("pulled_closer", prey)
            else:
                self.call("quiet")
        if self.true(theirs["gives_way"]["when"]):
            self.call("gives_way", theirs["ship"])
            self.say("see", theirs["gives_way"]["shows"])
            b["near"][key] = "away"

    def quests(self):
        s = self.s
        for i, v in self.of["quest"].items():
            q = s["quests"].get(i)
            if q is None and "starts_when" in v and self.true(v["starts_when"]):
                self.open(i)
                return True
            if q and "step" in q and self.true(self.step(i)["done_when"]):
                x = self.step(i)
                self.change(x.get("on_done", []))
                b = next((b for b in x.get("branches", []) if self.true(b["when"])), x)
                if "next" in b:
                    self.enter(i, b["next"])
                else:
                    end = next(e for e in v["endings"] if e["id"] == b["ends"])
                    s["quests"][i] = {"end": end["id"]}
                    self.log.add(("ending", i, end["id"]))
                    self.say("log", end["text"])
                    self.change(end.get("does", []))
                return True
        return False

    def open(self, i):
        self.log.add(("quest", i, v := self.of["quest"][i]["steps"][0]["id"]))
        self.enter(i, v)

    def enter(self, i, step):
        self.s["quests"][i] = {"step": step}
        self.log.add(("step", i, step))
        x = self.step(i)
        self.change(x.get("on_start", []))
        if not self.true(x["done_when"]):                              # done already: no goal that is out of date as soon as it is read
            self.say("log", x["goal"])

    def starts(self):
        for k in ("scene", "dialogue"):
            for i, v in self.of[k].items():
                if "starts_when" in v and i not in self.s["paused"] and (i not in self.s["done"] or v.get("again") and "speaks_to" not in json.dumps(v["starts_when"])) and v.get("room", self.s["room"]) == self.s["room"] and self.true(v["starts_when"]):
                    self.begin(i)
                    return True
        return False

    def begin(self, i):
        e = self.es[i]
        if e["kind"] == "quest":
            if i not in self.s["quests"]:
                self.open(i)
            return
        if e["kind"] == "battle":
            self.s["battle"] = {"id": i, "ordered": [], "turned": [], "called": {}, "beats": 0, "pulled": 0, "now": None, "near": {}, "shield": {}, "hull": {}}
            return
        v = e["values"]
        if v.get("room", self.s["room"]) != self.s["room"]:
            self.s["room"] = v["room"]
            if v["room"] not in self.s["been"]:
                self.s["been"].append(v["room"])
            self.say("room", self.room_name(v["room"]))
        for p in v.get("by_voice", []):
            if self.place(p) == self.s["room"] and self.es[p]["values"]["place"] == v.get("place"):
                self.log.add(("wrong", i, f"{p} is heard over the intercom in {self.s['room']}, where {p} should be standing right now"))
        if e["kind"] == "scene":
            for a in v["acts"]:
                if a["do"] == "say":
                    self.line(f"{i}.{a['id']}", a, v)
                elif a["do"] == "change":
                    self.change([a["does"]])
            self.s["done"].append(i)
            self.change(v.get("at_end", []))
            return
        for c in v.get("setting", []):
            self.say("does", self.cue(c, None))
        n = next((b["next"] for b in v.get("begins", []) if self.true(b["when"])), v["first"])
        self.s["talked"].append(i)
        self.talk(i, n)

    def line(self, at, n, v):
        self.log.add(("line", at))
        cues = n.get("performance", [])
        for c in cues:
            if c.get("when") == "before":
                self.say("does", self.cue(c, n["who"]))
        self.say("line", (self.es[n["who"]]["name"] + (" (voice)" if n["who"] in v.get("by_voice", []) else ""), n.get("marked", n["line"]), n["line"], [c for c in cues if "when" not in c], n["who"]))
        for c in cues:
            if c.get("when") == "after":
                self.say("does", self.cue(c, n["who"]))

    def talk(self, i, n, heard=False):
        v = self.of["dialogue"][i]
        self.s["paused"].pop(i, None)
        given = set()
        while n:
            x = v["nodes"][n]
            self.line(f"{i}.{n}", x, v)                                # taken up again: the last line once more, so that the answers make sense
            if not heard:
                self.change(x.get("does", []))
            heard = False
            if "answers_of" in x:                                      # the same questions again, without those that were asked
                n = x["answers_of"]
                x = v["nodes"][n]
            if "answers" not in x:
                n = next((b["next"] for b in x.get("branches", []) if self.true(b["when"])), x.get("next"))
                continue
            for c in x.get("waiting", []):
                self.say("does", self.cue(c, x["who"]))
            can = [(k, a) for k, a in enumerate(x["answers"], 1) if (n, k) not in given and ("needs" not in a or self.true(a["needs"]))]
            if not can:
                break
            pick = self.ask([(a["text"], a.get("means")) for _, a in can] + [("(Walk away.)", None)], ("answer", i, n))
            if pick == len(can):
                if v["again"]:
                    self.s["done"].append(i)
                else:
                    self.s["paused"][i] = n
                return
            k, a = can[pick]
            given.add((n, k))
            self.log.add(("answer", f"{i}.{n}.{k}"))
            if a.get("note") and a.get("noted", True):
                self.s["notes"].append(a["note"])
                self.say("note", a["note"])
            self.change(a.get("does", []))
            n = a.get("next")
        self.s["done"].append(i)

    def cue(self, c, who):
        who = self.es[c.get("who", who)]["name"].split()[0] if c.get("who", who) else ""
        what = next(k for k in c if k not in ("who", "mark", "when", "strength", "to", "on"))
        return f"{who} {what.replace('_', ' ')}" + ("" if c[what] is True else f" {c[what]}") + (f", {c['strength']}" if "strength" in c else "")

    # ------------------------------------------------------------ what the player can do
    def room_name(self, r):
        return CALLED.get(r, r.replace("Room_", "").replace("_", " "))

    def where(self, room):
        """The place that a room belongs to. The ids of rooms differ from place to place."""
        return next((v["place"] for k in ("dialogue", "scene", "thing") for v in self.of[k].values() if v.get("room") == room and "place" in v), "human_ship")

    def rooms(self):
        return sorted({v["room"] for k in ("dialogue", "scene", "thing") for v in self.of[k].values() if "room" in v and v.get("place") == self.where(self.s["room"])} | ({START["room"]} if self.where(self.s["room"]) == "human_ship" else set()))

    def moves(self):
        """Everything that can be done here and now, as (words, more, what, which)."""
        s, out = self.s, []
        for i, n in s["paused"].items():
            v = self.of["dialogue"][i]
            if v.get("room", s["room"]) == s["room"] and ("starts_when" not in v or any(self.true(v["starts_when"], p) for p in v["with"])) and ((who := v["nodes"][n]["who"]) in v.get("by_voice", []) or "day" not in self.of["character"][who] or self.place(who) == s["room"]):       # not once its time has passed
                out.append(("Take up the talk again: " + self.es[i]["name"], None, "resume", i))
        for p, v in self.of["character"].items():
            if self.place(p) == s["room"]:
                can = sorted((v["again"], i) for i, v in self.of["dialogue"].items() if "starts_when" in v and i not in s["paused"] and (v["again"] or i not in s["done"]) and p in v["with"]
                             and v.get("room", s["room"]) == s["room"] and self.true(v["starts_when"], p) and not self.true(v["starts_when"]))
                if can:
                    out.append(("Speak to " + self.es[p]["name"], None, "speak", can[0][1]))
        if s["battle"]:
            for o in self.of["battle"][s["battle"]["id"]]["orders"]:
                if s["battle"].get("last") != o["id"] and ("needs" not in o or self.true(o["needs"])):        # not the one that is being carried out
                    out.append((f"Say to {self.es[o['to']]['name']}: “{o['text']}”", o.get("means"), "order", o["id"]))
            out.append(("Say nothing. They go on", None, "beat", None))
        for i, v in self.of["thing"].items():
            if (v.get("carried") or v["room"] == s["room"]) and ("there_when" not in v or self.true(v["there_when"])):
                out.append(("Look at: " + self.es[i]["name"], None, "look", i))
        i = self.held()
        stays = i and self.step(i).get("holds", {}).get("stays") and s["paused"]
        for r in self.rooms():
            if r != s["room"] and not stays and (r in s["been"] or self.where(r) == "human_ship"):      # away from the ship only where a story has led already
                out.append(("Go to: " + self.room_name(r), None, "go", r))
        if not self.held() and s["facts"]["course_handed_over"]:          # nobody sets a course before it is theirs to set
            out.append(("Send the ship on a flight through the night, and go to bed", None, "fly", None))
            if "end" in s["quests"].get("first_night", {}):
                for i, v in self.of["quest"].items():                  # where a story waits. In the game every world on the chart can be chosen
                    c = v.get("starts_when", {})
                    c = next((x for x in c.get("all", []) if x.get("did") == "visited"), c)
                    if c.get("did") == "visited" and i not in s["quests"]:
                        out.append((f"Set a course for {self.es[c['to']]['name']}", None, "course", c["to"]))
        if not self.held():
            if "first_night" in s["quests"]:
                out.append(("Let time go by until the next watch", None, "wait", None))
            out.append(("Do something else for three weeks", None, "away", None))
        return out

    def here(self):
        people = [self.es[p]["name"] for p in self.of["character"] if self.place(p) == self.s["room"]]
        self.say("here", (self.room_name(self.s["room"]), self.clock(), people))

    def do(self, move):
        _, _, what, x = move
        s = self.s
        if what == "go":
            for i, v in self.of["quest"].items():                      # an encounter that the player walks away from is over, and nobody minds
                if "step" in s["quests"].get(i, {}) and v.get("meets") in s["paused"]:
                    del s["paused"][v["meets"]]
                    s["quests"][i] = {"end": v["if_passed"]}
                    self.log.add(("ending", i, v["if_passed"]))
                    self.say("log", next(e["text"] for e in v["endings"] if e["id"] == v["if_passed"]))
            s["room"] = x
        elif what == "resume":
            self.talk(x, s["paused"][x], heard=True)
        elif what == "speak":
            self.begin(x)
        elif what in ("order", "beat"):
            b = s["battle"]
            o = next((o for o in self.of["battle"][b["id"]]["orders"] if o["id"] == x), None)
            self.log.add(("order", f"{b['id']}.{x}"))
            if o and "objects" in o and o["id"] not in b["ordered"]:
                self.say("line", (self.es[o["to"]]["name"], o["objects"]["line"], o["objects"]["line"], [], o["to"]))
            if o and "note" in o and o["id"] not in b["ordered"]:
                s["notes"].append(o["note"])
                self.say("note", o["note"])
            self.change(o.get("does", []) if o else [])
            self.beat(o)
        elif what == "look":
            k, look = next((k, a) for k, a in enumerate(self.of["thing"][x]["looks"], 1) if "when" not in a or self.true(a["when"]))
            self.log.add(("look", f"{x}.{k}"))
            self.say("see", look["shows"])
            if "reads" in look:
                self.say("reads", look["reads"])
            can = [u for u in self.of["thing"][x].get("uses", []) if ("needs" not in u or self.true(u["needs"])) and not (u.get("once") and f"{x}.{u['id']}" in s["used"])]
            pick = self.ask([(u["text"], u.get("means")) for u in can] + [("(Leave it.)", None)], ("use", x)) if can else 0
            if pick >= len(can):
                return
            i, u = x, can[pick]
            self.log.add(("use", f"{i}.{u['id']}"))
            s["used"].append(f"{i}.{u['id']}")
            if "shows" in u:
                self.say("see", u["shows"])
            if u.get("note") and u.get("noted", True):
                s["notes"].append(u["note"])
                self.say("note", u["note"])
            self.change(u.get("does", []))
        elif what == "fly":
            s["hour"] += 24 - s["hour"] % 24 + (8 if "end" in s["quests"].get("first_night", {}) else 3)               # the first night is not slept through
            s["room"] = "Room_Officer_Quarters"
            self.deed("nights_under_way", "human_ship")
            self.say("time", self.clock())
        elif what == "course":
            s["hour"] += 24 - s["hour"] % 24 + 8
            s["room"] = "Room_Bridge"
            self.deed("nights_under_way", "human_ship")
            self.deed("visited", x)
            self.say("time", self.clock())
        elif what == "wait":
            s["hour"] += 8 - s["hour"] % 8
            self.say("time", self.clock())
        elif what == "away":
            s["hour"] += 21 * 24
            self.say("time", self.clock())
            for i, q in s["quests"].items():
                if "step" in q and "back" in self.step(i) and [i, q["step"]] not in s["away"]:       # once, and not each time
                    s["away"].append([i, q["step"]])
                    b = self.step(i)["back"]
                    self.line(f"{i}.{q['step']}.back", b, {})
                    self.log.add(("rested", i, q["step"]))
        self.settle()


# ================================================================ somebody plays
def show(plain):
    wrap = lambda t, a="", b=None: print(textwrap.fill(t, 110, initial_indent=a, subsequent_indent=a if b is None else b))

    def say(what, x):
        if what == "line":
            name, marked, line, cues, _ = x
            print()
            wrap((line if plain else marked), f"  {name.upper()}:  ", "      ")
            for c in cues if not plain else []:
                k = next(k for k in c if k not in ("who", "mark", "when", "strength", "to", "on"))
                wrap(f"{'[' + c['mark'] + '] ' if 'mark' in c else ''}{k.replace('_', ' ')} {'' if c[k] is True else c[k]}{' (' + c['strength'] + ')' if 'strength' in c else ''}", "        ")
        elif what == "does":
            if not plain:
                wrap(x, "        ~ ")
        elif what == "here":
            print()
            wrap(f"You are in {x[0]}. {x[1]}." + (f" Here: {', '.join(x[2])}." if x[2] else " Nobody is here."), "== ")
        elif what == "see":
            wrap(x, "  ")
        elif what == "reads":
            wrap(f"It reads: {x}", "  | ")
        elif what == "note":
            wrap(x, "  (pen) ")
        elif what == "log":
            wrap(x, "  (notes) ")
        elif what == "time":
            print(f"  ... {x}")
        elif what == "room":
            print(f"\n== You are in {x} now.")
    return say


def person(es, plain, moves=None):
    """Plays with somebody at the keyboard, or replays moves and stops where they end."""
    count, shown = [0], show(plain)
    quiet = [moves is not None and len(moves) > 0]

    def say(what, x):
        if not quiet[0]:
            shown(what, x)

    def ask(options, at):
        if moves is not None and count[0] < len(moves):
            n = moves[count[0]]
            count[0] += 1
            if count[0] == len(moves):
                quiet[0] = False                                       # only what the last move brings is new
            return n if n < len(options) else len(options) - 1
        print()
        for n, (t, more) in enumerate(options, 1):
            print(textwrap.fill(f"{n}  {t}" + (f"   ({more})" if more else ""), 110, initial_indent="  ", subsequent_indent="      "))
        if moves is not None:
            raise Stop
        while True:
            try:
                x = input("> ").strip()
            except EOFError:
                raise Stop
            if x in ("q", "quit"):
                raise Stop
            if x.isdigit() and 0 < int(x) <= len(options):
                return int(x) - 1
            print("  A number, or q to stop.")
    g = Game(es, say, ask)
    try:
        g.settle()
        while True:
            g.here()
            options = g.moves()
            g.do(options[ask([(a, b) for a, b, _, _ in options], ("move",))])
    except Stop:
        return g


# ================================================================ the script walks by itself
def onward(g):
    """Which move brings the story on: out of what holds the player, to where the next step is, or into the next night."""
    here, want, words = g.s["room"], None, {"Take up"}
    i = g.held()
    if i:
        v = g.of["quest"][i]
        out = v.get("holds", g.step(i).get("holds"))["way_out"]
        brings = lambda a: any(d.get("set") == out.get("fact") and d.get("to") == out.get("is") for d in a.get("does", []))
        for t in g.of["thing"].values():
            for u in t.get("uses", []):
                if ("needs" not in u or g.true(u["needs"])) and (brings(u) or any("start" in d and d["start"] not in g.s["done"] for d in u.get("does", []))) and ("there_when" not in t or g.true(t["there_when"])):
                    words |= {u["text"], "Look at: " + next(g.es[i]["name"] for i, x in g.of["thing"].items() if x is t)}
                    want = t.get("room", here)
        words |= {a["text"] for d in g.of["dialogue"].values() for n in d["nodes"].values() for a in n.get("answers", []) if brings(a)}
        words |= {f"Say to {g.es[o['to']]['name']}: “{o['text']}”" for b in g.of["battle"].values() for o in b["orders"] if brings(o)}
        want = want or next((d["room"] for x in ("scene", "dialogue") for k, d in g.of[x].items() if "starts_when" in d and "room" in d and k not in g.s["done"] and g.true(d["starts_when"])), None) or next((g.of["dialogue"][d].get("room") for d in g.s["paused"]), None)
    else:
        want = next((g.step(q)["where"]["room"] for q, x in g.s["quests"].items() if "step" in x and "where" in g.step(q)), None)
        if want is None:
            words.add("Send the ship") if "first_night" not in g.s["quests"] else None
            want = "Room_Engine"
    if want and want != here:
        words.add("Go to: " + g.room_name(want))
    return lambda o, at: any(o[0].startswith(w) for w in words)


def walk_all(es, walks):
    import statistics
    seen, ends, stuck, roads, words, wrong, tries, saved, mornings = set(), {}, [], {}, [], set(), {}, {}, {}
    for seed in range(walks):
        r, spoken, trail = random.Random(seed), [0], []
        bold, steps, likes, stays = r.random(), [0], {}, r.choice((0, 0, 30, 60, 90))            # some hurry through, others try everything

        def say(what, x):
            if what == "line":
                spoken[0] += len(x[2].split())

        def ask(options, at):
            """Prefers what has been tried least, so that rare roads are walked as well."""
            keys = [(at, o[0]) for o in options]
            soon = onward(g) if steps[0] < stays and "first_night" not in g.s["quests"] else None     # not before looking around
            late = onward(g) if steps[0] > 120 and (not free or g.held()) else None               # enough looked around: on with the story
            for n, o in enumerate(options):
                if late and late(o, at):
                    trail.append(o[0])
                    return n
            def taste(t):                                              # each walk is somebody with likings of their own
                if t not in likes:
                    likes[t] = 10 ** random.Random(f"{seed} {t}").uniform(-1, 1)
                return likes[t]
            w = [(0.05 if o[0].startswith(("(Walk away", "Set a course")) else 0.01 if soon and not at[0] == "move" and soon(o, at) else taste(o[0])) / (1 + tries.get(k, 0)) ** (0.5 if bold > 0.3 else 0) for o, k in zip(options, keys)]
            n = r.choices(range(len(options)), w)[0]
            tries[keys[n]] = tries.get(keys[n], 0) + 1
            trail.append(options[n][0])
            return n
        g = Game(es, say, ask)
        part = 3 * seed // walks                                       # the second third goes on from games saved in the evening, the last from the morning after the long night: each time from the least used
        pool = ({}, saved, mornings)[part]
        again, free = bool(pool), part == 2
        if again:
            k = min(pool, key=lambda k: (pool[k][1], r.random()))
            pool[k][1] += 1
            g.s, g.log, steps[0] = json.loads(pool[k][0]), set(pool[k][2]), 90
        else:
            g.settle()
        for turn in range(400):
            steps[0] += 1
            s = g.s
            if free and turn > 150 and not g.held():
                break
            if not again and "first_night" not in s["quests"] and not g.held():
                saved.setdefault(tuple(str(v) for f, v in s["facts"].items() if not es[f]["values"].get("silent")), [json.dumps(s), 0, set(g.log)])
            if not free and all("end" in s["quests"].get(q, {}) for q in ("the_watch_list", "first_night")):
                mornings.setdefault(tuple(str(s["facts"][f]) for f in s["facts"] if not es[f]["values"].get("silent")), [json.dumps(s), 0, set(g.log)])
            if not free and all("end" in s["quests"].get(q, {}) for q in ("the_watch_list", "first_night")) and "after_the_first_night" in s["done"] and (again or r.random() < 0.1):
                break
            options = g.moves()
            g.do(options[ask([(a, b) for a, b, _, _ in options], ("move", s["room"]))])
        else:
            stuck.append((seed, {q: x["step"] for q, x in g.s["quests"].items() if "step" in x} | {"room": s["room"], "paused": list(s["paused"]), "last": trail[-4:], "could still": [o[0] for o in g.moves() if not o[0].startswith("Go to")]}))
        seen |= g.log
        wrong |= {x[1:] for x in g.log if x[0] == "wrong"}
        if not again:
            words.append(spoken[0])
        loud = tuple(sorted((f, str(v)) for f, v in g.s["facts"].items() if not es[f]["values"].get("silent") and v != es[f]["values"]["start"]))
        ends[loud] = ends.get(loud, 0) + 1
        night = tuple(sorted(x[1] for x in g.log if x[0] == "line" and x[1].startswith(("first_night", "after_the_first"))))
        roads[night] = roads.get(night, 0) + 1
        for q, x in g.s["quests"].items():
            tries[("end", q, x.get("end", "open"))] = tries.get(("end", q, x.get("end", "open")), 0) + 1
    bad = []
    for i, e in es.items():
        v = e["values"]
        if e["kind"] == "dialogue":
            for n, x in v["nodes"].items():
                if ("line", f"{i}.{n}") not in seen:
                    bad.append(f"{i}.{n} was never heard")
                same = {}
                for k, a in enumerate(x.get("answers", []), 1):
                    if ("answer", f"{i}.{n}.{k}") not in seen:
                        bad.append(f"{i}.{n}: answer {k} was never given: {a['text']}")
                    same.setdefault((a.get("next"), json.dumps(a.get("does", []))), []).append(k)
                bad += [f"{i}.{n}: answers {' and '.join(map(str, k))} do the same, so they differ only in tone" for k in same.values() if len(k) > 1]
        elif e["kind"] == "scene":
            bad += [f"{i}.{a['id']} was never heard" for a in v["acts"] if a["do"] == "say" and ("line", f"{i}.{a['id']}") not in seen]
        elif e["kind"] == "thing":
            bad += [f"{i}: look {k} was never seen" for k in range(1, len(v["looks"]) + 1) if ("look", f"{i}.{k}") not in seen]
            bad += [f"{i}.{u['id']} was never done" for u in v.get("uses", []) if ("use", f"{i}.{u['id']}") not in seen]
        elif e["kind"] == "battle":
            bad += [f"{i}: the order {o['id']} was never given" for o in v["orders"] if ("order", f"{i}.{o['id']}") not in seen]
            bad += [f"{i}: the turn {t['id']} never came" for t in v.get("turns", []) if ("turn", i, t["id"]) not in seen]
            bad += [f"{i}: the end {x['id']} was never reached" for x in v["ends"] if ("battle", i, x["id"]) not in seen]
        elif e["kind"] == "quest":
            bad += [f"{i}: the step {x['id']} was never reached" for x in v["steps"] if ("step", i, x["id"]) not in seen]
            bad += [f"{i}: nobody rested at the step {x['id']}" for x in v["steps"] if "back" in x and ("rested", i, x["id"]) not in seen]
            bad += [f"{i}: the ending {x['id']} was never reached" for x in v["endings"] if ("ending", i, x["id"]) not in seen]
    asked = json.dumps([[v[k] for k in v if k != "nodes"] + [x for x in [v.get("nodes")] if x] for e in es.values() if e["kind"] in STORY for v in [e["values"]]])
    bad += [f"{i}: nothing asks for it" for i, e in es.items() if e["kind"] == "fact" and f'"fact": "{i}"' not in asked]
    bad += [f"{i}: {t}" for i, t in sorted(wrong)]
    for seed, q in stuck[:5]:
        bad.append(f"walk {seed} came to no end: {q}")
    total = sum(len(e["values"].get("nodes", {})) + sum(a["do"] == "say" for a in e["values"].get("acts", [])) for e in es.values() if e["kind"] in STORY)
    print(f"{walks} walks, {len(stuck)} without an end. {total} lines, of which {sum(x[0] == 'line' for x in seen)} were heard (with what people say to somebody who was away).")
    print(f"{len(ends)} different ends in what the story remembers. {len(roads)} different courses of the night.")
    for (_, q, x), n in sorted((k, n) for k, n in tries.items() if k[0] == "end"):
        print(f"  {q}: {x} in {n} walks")
    w = sorted(words)
    print(f"Speech on one way through, at 150 words a minute: {w[len(w) // 10] / 150:.1f} to {w[-len(w) // 10] / 150:.1f} minutes, usually {statistics.median(w) / 150:.1f}.")
    for b in bad:
        print("LOOK   ", b)
    return 1 if bad else 0


def main(args):
    sys.stdout.reconfigure(encoding="utf-8")
    flag = lambda f: f in args and not args.remove(f)
    raw, plain = flag("--entries"), flag("--plain")
    es = load(raw)
    if args[:1] == ["--all"]:
        sys.exit(walk_all(es, int(args[1]) if len(args) > 1 else 9000))
    if args[:1] == ["--game"]:
        moves = []
        if os.path.exists(args[1]):
            with open(args[1], encoding="utf-8") as f:
                moves = json.load(f)
        new = [int(x) - 1 for x in args[2:]]
        g = person(es, plain, moves + new)
        with open(args[1], "w", encoding="utf-8") as f:
            json.dump(moves + new, f)
        if g.s["notes"] and not new:
            print("\n  Your notes: " + " / ".join(g.s["notes"]))
        return
    person(es, plain)


if __name__ == "__main__":
    main(sys.argv[1:])
