"""Simple fights between the ships of catalog.json, to show that no ship always wins and that each one is good at its own job.

    python catalog/duels.py              duels, jobs, hand weapons and trade, in numbers
    python catalog/duels.py <id> <id>    one fight, told second by second

It is a rough model, and says nothing about a good pilot: two ships on a line, each holding the distance that it likes. A shield takes the hits
until it is gone, then the hull does. Beams fade to half at the end of their range, and torpedoes need time to arrive. A weakened hull shoots
less. A ship that has lost its shield and too much hull turns away and charges its jump; it can't shoot meanwhile, and can't jump while something
pulls it harder than its own engines push. Every shot does its average damage, so a fight always ends the same way.
Run tools/catalog.py first. Numbers that decide all this are in balance.json.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ALL = json.load(open(os.path.join(HERE, "catalog.json"), encoding="utf-8"))["entries"]
B = json.load(open(os.path.join(HERE, "balance.json"), encoding="utf-8"))
S, STEP = B["ship"], .5
CUT = 15                                     # parts of the great loop: losing one stops its jump, and it breaks off to heal


class Side:
    def __init__(self, i, fires_from=0, shield=1.0, hull=1.0, flee=False, away=False, raised=0):
        e = ALL[i]
        v = self.v = e["values"]
        self.id, self.name, self.fires_from, self.flee, self.raised = i, e["name"], fires_from, flee, raised
        self.full, self.hull_full = v.get("shield", {}).get("strength", 0), v["hull"]["strength"]
        self.shield, self.hull = self.full * shield, self.hull_full * hull
        self.stops, f = v["hull"]["stops_share"], v.get("flight", {"acceleration_ms2": 0, "top_speed_ms": 0, "thrust_kn": 1e12})
        self.acc, self.top, self.thrust = f["acceleration_ms2"], f["top_speed_ms"], f["thrust_kn"]
        self.speed, self.hit_at, self.charge, self.state, self.long = 0, -99, 0, "fights", max(e["size_m"].values())
        st = v.get("stance", {"distance_m": 2000, "leaves_at": 0})
        self.wants, self.leaves = st["distance_m"], st["leaves_at"]
        # a cut loop ends the chase, as its own text says
        self.loop = self.hull_full * (1 - 1 / CUT) if i == "joined_ship" else 0
        self.guns = []
        for k in ("beam", "torpedo"):
            if k in v:
                w = v[k]
                self.guns.append(dict(k=k, damage=w["per_s_all"] * w["interval_s"], every=w["interval_s"], reach=w["range_m"], next=fires_from, left=w.get("carried", 10 ** 9), per=w["mounts"]))
        self.pull = v.get("tractor", {"range_m": 0, "pull_kn": 0})

    def takes(self, x, t):
        self.hit_at = t
        if t < self.raised:
            pass
        elif self.shield > 0:
            y = min(x, self.shield)
            self.shield, x = self.shield - y, x - y
        self.hull -= x * (1 - self.stops)

    def strength(self):
        return .5 + .5 * max(0, self.hull / self.hull_full)


def fight(a, b, distance=4000, seconds=900, tell=False):
    """a and b: lists of Side. Returns what became of each and when it ended. Each shoots at the first enemy still there."""
    d, air, t = distance, [], 0
    while t < seconds:
        t += STEP
        for us, them in ((a, b), (b, a)):
            alive = [s for s in them if s.state == "fights"]
            for s in us:
                if s.state != "fights":
                    continue
                if not alive:
                    continue
                foe = alive[0]
                leaving = s.flee or (s.hull + s.shield < s.leaves * (s.hull_full + s.full) and s.leaves)
                held = sum(o.pull["pull_kn"] for o in alive if d < o.pull["range_m"])
                want = 1e9 if leaving else s.wants
                grip = max(0, 1 - held / s.thrust)
                aim = (1 if want > d + 100 else -1 if want < d - 100 else 0) * s.top * (grip if want > d else 1)
                s.speed += max(-s.acc * STEP, min(s.acc * STEP, aim - s.speed))
                if leaving and s.acc:
                    s.charge = s.charge + STEP if held < s.thrust and s.v["speed_ly_day"] else 0
                    if s.charge >= s.v["jump_charge_s"] or d > 25000:
                        s.state = "left"
                        tell and print(f"{t:6.1f} s  {s.name} is gone, with {max(0, s.hull / s.hull_full):.0%} of its hull")
                        continue
                if s.full and t - s.hit_at > S["shield_recharge_delay_s"]:
                    s.shield = min(s.full, s.shield + s.full * S["shield_recharge_share_per_s"] * STEP)
                if leaving:
                    continue
                for g in s.guns:
                    if t >= g["next"] and d <= g["reach"] and g["left"] > 0:
                        g["next"], g["left"] = t + g["every"], g["left"] - g["per"]
                        small = min(1, .4 + foe.long / 100) if g["k"] == "beam" else min(1, .2 + foe.long / 80)
                        x = g["damage"] * s.strength() * small
                        if g["k"] == "beam":
                            foe.takes(x * (1 if d < g["reach"] / 2 else 1.5 - d / g["reach"]), t)
                        else:
                            air.append((t + d / S["torpedo_speed_ms"], foe, x))
        for hit in [h for h in air if h[0] <= t]:
            air.remove(hit)
            hit[1].state == "fights" and hit[1].takes(hit[2], t)
        d = max(50, d + STEP * (max((s.speed for s in a if s.state == "fights"), default=0) + max((s.speed for s in b if s.state == "fights"), default=0)))
        for s in a + b:
            if s.state == "fights" and s.hull < s.hull_full * S["disabled_at_hull_share"]:
                s.state = "disabled"
            elif s.state == "fights" and s.loop and s.hull < s.loop:
                s.state = "cut"
            else:
                continue
            tell and print(f"{t:6.1f} s  {s.name} is {s.state}")
        if tell and t % 20 == 0:
            print(f"{t:6.1f} s  {d:6.0f} m   " + "   ".join(f"{s.name}: shield {max(0, s.shield):.0f}, hull {max(0, s.hull):.0f}" for s in a + b if s.state == "fights"))
        if not any(s.state == "fights" for s in a) or not any(s.state == "fights" for s in b):
            break
    return t


SHIPS = [i for i in "human_ship marowen_ship oshene_ship selvane_ship brannoc_ship pellin_ship ombrey_ship hallin_ship stelk_ship amarit_ship lorune_ship kesh_ship joined_ship".split() if i in ALL]


def duels():
    print("DUELS. Both ready, 4 km apart. Row against column: W its enemy is beaten, d its enemy is driven off, L beaten, l had to leave, - neither")
    print(" " * 14 + " ".join(f"{i.split('_')[0][:5]:>5}" for i in SHIPS) + "    W   d   -   l   L")
    table = {}
    for x in SHIPS:
        row = []
        for y in SHIPS:
            if x == y:
                row.append(".")
                continue
            a, b = Side(x), Side(y)
            fight([a], [b])
            row.append("W" if b.state in ("disabled", "cut") and a.state == "fights" else "L" if a.state in ("disabled", "cut") else "d" if b.state == "left" else "l" if a.state == "left" else "-")
        table[x] = row
        print(f"{x.split('_')[0]:14}" + " ".join(f"{c:>5}" for c in row) + "  " + " ".join(f"{row.count(c):3}" for c in "Wd-lL"))
    return table


def jobs():
    """One test for each ship: what its culture wants to do in a fight (universe-guide.md, section 3)."""
    others = lambda i: [x for x in SHIPS if x not in (i, "joined_ship")]
    out = []

    def say(i, job, ok, how):
        out.append(ok)
        print(f"{'OK  ' if ok else 'FAIL'} {ALL[i]['name'] if i in ALL else i:21} {job}: {how}")

    def last(i, foes, hold, **k):
        """Holds its place without shooting, then leaves. True if it gets away."""
        s = Side(i, fires_from=10 ** 9, **k)
        f = [Side(x) for x in foes]
        t = fight([s], f, distance=2500, seconds=hold)
        if s.state != "fights":
            return False
        s.flee = True
        air_t = fight([s], f, distance=2500, seconds=120)
        return s.state == "left" and t + air_t > hold

    n = [x for x in others("human_ship") if last("human_ship", [x], 30)]
    say("human_ship", "holds fire for 30 s to talk, and still gets everyone home", len(n) >= 10, f"against {len(n)} of {len(others('human_ship'))} ships")
    n = [x for x in others("marowen_ship") if last("marowen_ship", [x], 0)]
    say("marowen_ship", "leaves together, all three hulls alive", len(n) >= 10, f"from {len(n)} of 11 ships")
    sees = ALL["oshene_ship"]["values"]
    n = [x for x in others("oshene_ship") if ALL[x]["values"]["seen_at_m"] > sees["seen_at_m"] * 1.2]
    say("oshene_ship", "is never there: sees others before it is seen", len(n) >= 10, f"{len(n)} of 11; it shows at {sees['seen_at_m']} m")
    n = []
    for x in others("selvane_ship"):
        a, b = Side("selvane_ship"), Side(x, fires_from=6, raised=S["shield_raise_s"] + 3)
        fight([a], [b], distance=2500, seconds=25)
        lost = 1 - max(0, b.hull + b.shield) / (b.hull_full + b.full)
        a.flee = True
        if b.state == "fights":
            fight([a], [b], distance=3500, seconds=60)
        n += [lost] if a.state in ("left", "fights") and a.hull > a.hull_full * .25 else []
    say("selvane_ship", "strikes once from hiding and is gone in under a minute", len(n) >= 9 and sum(n) / len(n) > .25, f"away from {len(n)} of 11, and took {sum(n) / max(1, len(n)):.0%} of their strength on average")
    held = {}
    for x in SHIPS[:-1]:
        a = Side(x)
        a.wants, a.leaves = 60, 0
        t = fight([a], [Side("stelk_station")], distance=4000, seconds=300)
        held[x] = t
    rank = sorted(held, key=held.get, reverse=True)
    say("brannoc_ship", "goes through the gate of the strongest station first", rank[0] == "brannoc_ship" and held["brannoc_ship"] > 4000 / ALL["brannoc_ship"]["values"]["flight"]["top_speed_ms"] + 20,
        "lasts under its fire for " + ", ".join(f"{held[x]:.0f} s ({x.split('_')[0]})" for x in rank[:4]))
    n = [x for x in others("pellin_ship") if last("pellin_ship", [x], 0)]
    say("pellin_ship", "runs", len(n) == 11, f"from {len(n)} of 11 ships")
    cost = []
    for x in others("ombrey_ship"):
        a, b = Side("ombrey_ship"), Side(x)
        b.leaves = a.leaves = 0
        fight([a], [b])
        cost.append(1 if b.state != "fights" else 1 - max(0, b.hull + b.shield) / (b.hull_full + b.full))
    say("ombrey_ship", "makes attacking it a bad investment", min(cost) > .45, f"whoever fights it to the end loses at least {min(cost):.0%} of its strength, {sum(cost) / len(cost):.0%} on average")
    h, r = ALL["hallin_ship"]["values"]["shield"]["strength"], {x: ALL[x]["values"].get("shield", {}).get("strength", 0) for x in SHIPS}
    foe = ALL["kesh_ship"]["values"]
    fire = foe["beam"]["per_s_all"] + foe["torpedo"]["per_s_all"]
    say("hallin_ship", "stands between the danger and a ferry full of people", h * .7 / fire > 40, f"its widened shield (70%) lasts {h * .7 / fire:.0f} s under a Kesh ship; the ferry alone {ALL['ferry']['values']['hull']['strength'] * .75 / fire:.0f} s")
    grip = [x for x in others("stelk_ship") if ALL["stelk_ship"]["values"]["tractor"]["pull_kn"] >= ALL[x]["values"]["flight"]["thrust_kn"]]
    far = Side("pellin_ship", flee=True)
    fight([far], [Side("stelk_ship")], distance=3000, seconds=120)
    near = Side("pellin_ship", flee=True)
    fight([near], [Side("stelk_ship")], distance=800, seconds=120)
    say("stelk_ship", "stops a ship and takes it whole", len(grip) >= 6 and far.state == "left" and near.state == "disabled",
        f"its pull holds {len(grip)} of 11. The Pellin ship escapes from 3 km ({far.state}) and not from 800 m ({near.state})")
    ok = last("amarit_ship", ["kesh_ship"], 45)
    say("amarit_ship", "stays 45 s under fire from a Kesh ship while people board, then jumps", ok, "gets away" if ok else "is lost")
    say("lorune_ship", "protects the archive", r["lorune_ship"] / ALL["lorune_ship"]["values"]["mass_t"] >= sorted(r[x] / ALL[x]["values"]["mass_t"] for x in SHIPS)[-4],
        f"{r['lorune_ship'] / ALL['lorune_ship']['values']['mass_t'] * 1000:.0f} points of shield for each 1000 t; the human ship has {r['human_ship'] / ALL['human_ship']['values']['mass_t'] * 1000:.0f}")
    won, lost, hurt = 0, 0, 0
    for x in others("kesh_ship"):
        pack, b = [Side("kesh_ship") for _ in range(3)], Side(x)
        fight(pack, [b])
        won += b.state != "fights"
        lost += sum(s.state != "fights" for s in pack)
        hurt += sum(1 - max(0, s.hull) / s.hull_full for s in pack) / 11
    alone = sum(1 for x in others("kesh_ship") if (lambda a, b: (fight([a], [b]), b.state != "fights" and a.state == "fights")[1])(Side("kesh_ship"), Side(x)))
    say("kesh_ship", "wins in numbers, at a cost", won >= 10 and hurt > .1 and alone < won, f"a pack of three beats or drives off {won} of 11, and pays with {hurt:.0%} of one hull on average and {lost} ships in all; alone it manages {alone}")
    u, one = Side("joined_ship"), Side("human_ship")
    one.leaves = 0
    fight([u], [one], seconds=1200)
    v, team = Side("joined_ship"), [Side(x) for x in ("human_ship", "brannoc_ship", "ombrey_ship")]
    for s in team:
        s.leaves = 0
    t = fight([v], team, seconds=1200)
    say("joined_ship", "beats one ship alone, and three together cut its loop", one.state == "disabled" and v.state == "cut", f"alone: the human ship is {one.state}. Together: the loop is {v.state} after {t:.0f} s, {sum(s.state == 'fights' for s in team)} of 3 still fight")
    return all(out)


def hands():
    guns = [i for i, e in ALL.items() if e["kind"] == "ranged_weapon"]
    if not guns:
        return
    print("\nHAND WEAPONS. Seconds until a healthy adult is out of the fight, stun or kill, whichever is faster, with every shot a hit")

    def takes(v, d):
        if d > v["range_m"]:
            return None
        per = max(v["damage"], v.get("stun", 0)) * (1 if d < v["range_m"] / 2 else 1.5 - d / v["range_m"])
        shots = -(-100 // per)
        return (shots - 1) * v["interval_s"] + (shots - 1) // v["shots"] * v["reload_s"]
    best = {}
    for i in guns:
        v = ALL[i]["values"]
        row = [takes(v, d) for d in (5, 20, 50, 100, 200)]
        best[i] = row
        print(f"  {ALL[i]['name']:18}" + " ".join(f"{'-' if x is None else format(x, '.1f'):>6}" for x in row))
    print("  at                     5     20     50    100    200 m")
    for k in range(5):
        fine = {i: r[k] for i, r in best.items() if r[k] is not None}
        print(f"  fastest at {(5, 20, 50, 100, 200)[k]:3} m: " + ", ".join(ALL[i]["name"] for i in sorted(fine, key=fine.get)[:3]))


def trade():
    goods = {i: e["values"] for i, e in ALL.items() if e["kind"] in ("good", "material")}
    if not goods:
        return
    T, t = B["trade"], ALL["trader"]["values"]
    homes = {e["culture"]: e["values"]["position_ly"] for e in ALL.values() if e["kind"] == "system" and e["culture"] != "none" and e["values"].get("position_ly")}
    print(f"\nTRADE. What a family trader ({t['cargo_t']} t, {t['speed_ly_day']} ly a day, {t['cost_marks_per_day']} marks a day) clears on its best lawful trips, a day")
    hold_m3, rows = 420, []
    for a in homes:
        for b in homes:
            if a == b or "kesh" in (a, b) or "joined" in (a, b):
                continue
            days = sum((x - y) ** 2 for x, y in zip(homes[a], homes[b])) ** .5 / t["speed_ly_day"] + 4
            for i, g in goods.items():
                if a in g["made_by"] and (b in g["wanted_by"] or b in g["banned_by"]):
                    n = min(t["cargo_t"] * 1000 / g["mass_kg"], hold_m3 / g["volume_m3"], 12000 / (g["price"] * T["maker_sells_at"]))
                    bad = b in g["banned_by"]
                    gain = n * g["price"] * ((T["banned_pays"] if bad else T["wanter_pays"]) - T["maker_sells_at"])
                    rows.append((gain / days - t["cost_marks_per_day"], i, a, b, days, bad))
    for lawful in (True, False):
        r = sorted((x for x in rows if x[5] != lawful), reverse=True)
        print("  " + ("lawful:   " if lawful else "forbidden:") + f" {sum(x[0] > 0 for x in r)} of {len(r)} trips pay. Best: " + "; ".join(f"{ALL[i]['name']} {a} to {b} {g:.0f}" for g, i, a, b, _, _ in r[:4]))
    both = sorted({x[2] for x in rows if x[0] > 0}), sorted({x[3] for x in rows if x[0] > 0})
    few = [c for c in homes if c not in ("kesh", "joined") and min(sum(c in g[k] for g in goods.values()) for k in ("made_by", "wanted_by")) < 3]
    print("  every trading people makes and wants at least three things" if not few else f"  TOO LITTLE TRADE: {few}")
    print(f"  with a hold of {hold_m3} m3 and 12,000 marks to spend. Paying trips start at {len(both[0])} home worlds and end at {len(both[1])}")


if __name__ == "__main__":
    if len(sys.argv) == 3:
        fight([Side(sys.argv[1])], [Side(sys.argv[2])], tell=True)
    else:
        t = duels()
        always = [i for i, r in t.items() if r.count("W") + r.count("d") == len(r) - 1]
        print("  nobody beats every other ship\n" if not always else f"  ALWAYS WINS: {always}\n")
        print("JOBS. Each ship at what its people want to do in a fight")
        fine = jobs()
        hands()
        trade()
        sys.exit(0 if fine and [i for i in always if i != "joined_ship"] == [] else 1)
