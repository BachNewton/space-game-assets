"""Simple fights between the ships of catalog.json, to show that no ship always wins and that each one is good at its own job.

    python catalog/duels.py              duels, jobs, hand weapons and trade, in numbers
    python catalog/duels.py <id> <id>    one fight, told second by second

It is a rough model, and says nothing about a good pilot. Ships move in a plane with a position, a velocity and a heading. Nothing slows them but their
own engines: to stop, a ship turns round and brakes with its main engines, or uses its weaker thrusters. Each one steers for the distance that it likes.
A shield takes the hits until it is gone, then the hull does. Beams hit at once, in any direction, and fade to half at the end of their range. A torpedo
starts with the velocity of its ship, flies, steers until it burns out and then coasts; it hits if it passes through the enemy. A weakened hull shoots less.
A ship that has lost its shield and too much hull flies away and charges its jump; it can't shoot meanwhile, and can't jump while something pulls it harder than its
own engines push. Every shot does its average damage, so a fight always ends the same way.
Run tools/catalog.py first. Numbers that decide all this are in balance.json.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ALL = json.load(open(os.path.join(HERE, "catalog.json"), encoding="utf-8"))["entries"]
B = json.load(open(os.path.join(HERE, "balance.json"), encoding="utf-8"))
S, STEP = B["ship"], .25
CUT = 15                                     # parts of the great loop: losing one stops its jump, and it breaks off to heal


class Side:
    def __init__(self, i, fires_from=0, shield=1.0, hull=1.0, flee=False, raised=0):
        e = ALL[i]
        v = self.v = e["values"]
        self.id, self.name, self.flee, self.raised = i, e["name"], flee, raised
        self.full, self.hull_full = v.get("shield", {}).get("strength", 0), v["hull"]["strength"]
        self.shield, self.hull = self.full * shield, self.hull_full * hull
        self.stops, f = v["hull"]["stops_share"], v.get("flight")
        self.push, self.thrust, self.mass = f and f["acceleration_ms2"], f["thrust_kn"] if f else 1e12, v["mass_t"]
        self.turn, self.turn_more = (math.radians(f["turn"]["yaw"][k]) for k in ("greatest_deg_s", "acceleration_deg_s2")) if f else (0, 0)
        self.at, self.speed, self.gained, self.next, self.heading, self.spin = [0, 0], [0, 0], [0, 0], [0, 0], 0, 0
        self.hit_at, self.charge, self.state, self.long = -99, 0, "fights", max(e["size_m"].values())
        st = v.get("stance", {"distance_m": 2000, "leaves_at": 0})
        self.wants, self.leaves = st["distance_m"], st["leaves_at"]
        # a cut loop ends the chase, as its own text says
        self.loop = self.hull_full * (1 - 1 / CUT) if i == "joined_ship" else 0
        self.guns = []
        for k in ("beam", "torpedo"):
            if k in v:
                w = v[k]
                self.guns.append(dict(w, k=k, all=w["per_s_all"] * w["interval_s"], next=fires_from, left=w.get("carried", 10 ** 9)))
        self.pull = v.get("tractor", {"range_m": 0, "pull_kn": 0})

    def steer(self, foe, leaving, pulled):
        """Turns, and decides how to push in this step. pulled: what tractor beams add, in m/s2."""
        if not self.push:
            return
        gap = [foe.at[k] - self.at[k] for k in (0, 1)]
        far = math.hypot(*gap) or 1
        to, rel = [g / far for g in gap], [self.speed[k] - foe.speed[k] for k in (0, 1)]
        main = self.push["forward"]
        if leaving:
            need = [-to[0] * 1e6, -to[1] * 1e6]
        else:                                                         # the speed from which it can still turn round and stop in time
            miss = far - self.wants
            flip = math.pi / self.turn + self.turn / self.turn_more
            brake = max(main * (math.sqrt(flip * flip + 2 * abs(miss) / main) - flip), math.sqrt(2 * self.push["back"] * abs(miss)))
            want = math.copysign(brake, miss) * .9
            need = [to[k] * want - rel[k] + foe.gained[k] for k in (0, 1)]                # in one second, and as the enemy speeds up, so must it
        aim = need if math.hypot(*need) > self.push["back"] else to
        off = (math.atan2(aim[1], aim[0]) - self.heading + math.pi) % (2 * math.pi) - math.pi
        spin = math.copysign(min(self.turn, math.sqrt(1.6 * self.turn_more * abs(off)), abs(off) / STEP), off)
        self.spin += max(-self.turn_more * STEP, min(self.turn_more * STEP, spin - self.spin))
        self.heading += self.spin * STEP
        c, s = math.cos(self.heading), math.sin(self.heading)
        ahead = max(-self.push["back"], min(main, need[0] * c + need[1] * s))
        side = max(-self.push["sideways"], min(self.push["sideways"], need[1] * c - need[0] * s))
        self.next = [ahead * c - side * s + pulled[0], ahead * s + side * c + pulled[1]]

    def move(self):
        self.gained = self.next
        for k in (0, 1):
            self.at[k] += (self.speed[k] + self.gained[k] * STEP / 2) * STEP
            self.speed[k] += self.gained[k] * STEP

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


def fly(x, t):
    """One step of a torpedo: x is at, speed, nose, lit (seconds of engine left), foe, harm, g (its weapon). True when it is over."""
    foe, g = x["foe"], x["g"]
    gap = [foe.at[k] - x["at"][k] for k in (0, 1)]
    rel = [x["speed"][k] - foe.speed[k] for k in (0, 1)]
    push = [0, 0]
    if x["lit"] > 0:
        far = math.hypot(*gap) or 1
        to = [g_ / far for g_ in gap]
        closing = rel[0] * to[0] + rel[1] * to[1]
        drift = [rel[k] - closing * to[k] for k in (0, 1)]                            # it pushes at the target, and against what would carry it past
        arrive = max(.5, far / max(50, closing))
        aim = [to[k] * g["acceleration_ms2"] - 3 * drift[k] / arrive for k in (0, 1)]
        off = (math.atan2(aim[1], aim[0]) - x["nose"] + math.pi) % (2 * math.pi) - math.pi
        most = math.radians(g["turn_deg_s"]) * STEP
        x["nose"] += max(-most, min(most, off))
        share = min(1, x["lit"] / STEP)
        push = [g["acceleration_ms2"] * share * f(x["nose"]) for f in (math.cos, math.sin)]
        x["lit"] -= STEP
    step = [(rel[k] + push[k] * STEP / 2) * STEP for k in (0, 1)]                         # seen from the target, so that a fast one can't jump over it
    long = step[0] ** 2 + step[1] ** 2 or 1
    u = max(0, min(1, (gap[0] * step[0] + gap[1] * step[1]) / long))
    for k in (0, 1):
        x["at"][k] += (x["speed"][k] + push[k] * STEP / 2) * STEP
        x["speed"][k] += push[k] * STEP
    if math.hypot(gap[0] - step[0] * u, gap[1] - step[1] * u) < max(15, foe.long / 4):
        if foe.state == "fights":
            foe.takes(x["harm"], t)
        return True
    return x["lit"] <= 0 and gap[0] * step[0] + gap[1] * step[1] <= 0                       # burnt out, and the target is getting away


class Fight:
    """a and b: lists of Side, both at rest and facing each other. Each shoots at the first enemy still there."""
    def __init__(self, a, b, distance=4000, tell=False):
        self.a, self.b, self.air, self.t, self.tell = a, b, [], 0, tell
        for us, x, way in ((a, 0, 0), (b, distance, math.pi)):
            for n, s in enumerate(us):
                s.at, s.speed, s.heading, s.spin = [x, 400.0 * n], [0, 0], way, 0

    def run(self, seconds):
        """Goes on for so long, or until one side is gone. Returns the time on the clock."""
        a, b, air, tell, end = self.a, self.b, self.air, self.tell, self.t + seconds
        on = lambda us: [s for s in us if s.state == "fights"]
        while self.t < end and on(a) and on(b):
            self.t += STEP
            t, moves, struck = self.t, [], []
            for us, them in ((on(a), on(b)), (on(b), on(a))):
                for s in us:
                    foe = them[0]
                    d = math.dist(s.at, foe.at)
                    leaving = s.flee or (s.hull + s.shield < s.leaves * (s.hull_full + s.full) and s.leaves)
                    held, pulled = 0, [0, 0]
                    for o in them:                                    # a tractor beam holds on to whoever wants to get away
                        r = math.dist(s.at, o.at)
                        if r < o.pull["range_m"] and (leaving or s.wants > r):
                            held += o.pull["pull_kn"]
                            to = [(o.at[k] - s.at[k]) / (r or 1) for k in (0, 1)]
                            if sum((s.speed[k] - o.speed[k]) * to[k] for k in (0, 1)) < 30:           # without pulling it into its own hull
                                pulled = [pulled[k] + to[k] * o.pull["pull_kn"] / s.mass for k in (0, 1)]
                    moves.append((s, foe, leaving, pulled))
                    if leaving and s.push:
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
                        if t >= g["next"] and d <= g["range_m"] and g["left"] > 0:
                            g["next"], g["left"] = t + g["interval_s"], g["left"] - g["mounts"]
                            small = min(1, .4 + foe.long / 100) if g["k"] == "beam" else min(1, .2 + foe.long / 80)
                            x = g["all"] * s.strength() * small
                            if g["k"] == "beam":
                                struck.append((foe, x * (1 if d < g["range_m"] / 2 else 1.5 - d / g["range_m"])))
                            else:
                                way, go = math.atan2(foe.at[1] - s.at[1], foe.at[0] - s.at[0]), g["launch_speed_relative_ms"]
                                air.append(dict(at=list(s.at), speed=[s.speed[0] + go * math.cos(way), s.speed[1] + go * math.sin(way)], nose=way, lit=g["burn_s"], foe=foe, harm=x, g=g))
            for foe, x in struck:                                     # all at once, so that it doesn't matter who is asked first
                foe.takes(x, t)
            for x in list(air):
                fly(x, t) and air.remove(x)
            for s, foe, leaving, pulled in moves:
                s.state == "fights" and s.steer(foe, leaving, pulled)
            for s in a + b:
                s.state == "fights" and s.move()
            for s in a + b:
                if s.state == "fights" and s.hull < s.hull_full * S["disabled_at_hull_share"]:
                    s.state = "disabled"
                elif s.state == "fights" and s.loop and s.hull < s.loop:
                    s.state = "cut"
                else:
                    continue
                tell and print(f"{t:6.1f} s  {s.name} is {s.state}")
            if tell and t % 10 == 0 and on(a) and on(b):
                x, y = on(a)[0], on(b)[0]
                print(f"{t:6.1f} s  {math.dist(x.at, y.at):6.0f} m apart, {math.dist(x.speed, y.speed):4.0f} m/s   " + "   ".join(f"{s.name}: shield {max(0, s.shield):.0f}, hull {max(0, s.hull):.0f}" for s in (x, y)))
        return self.t


def fight(a, b, distance=4000, seconds=900, tell=False):
    return Fight(a, b, distance, tell).run(seconds)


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


class Assault(Side):
    """Comes in from far away, as fast as it can and still stop at the gate. It turns round and brakes with its main engines, or brakes at once with
    its thrusters, whichever lets it come in faster."""
    def plan(self, way):
        turn = math.pi / self.turn + self.turn / self.turn_more
        main, back = self.push["forward"], self.push["back"]
        fast = main * (math.sqrt(turn * turn + 2 * way / main) - turn)
        slow = math.sqrt(2 * back * way)
        self.fast, self.coast, self.brake = (fast, turn, main) if fast > slow else (slow, 0, back)
        self.clock = 0
        return self.fast

    def steer(self, foe, leaving, pulled):
        before = max(0, min(self.speed[0], self.fast - self.brake * max(0, self.clock - self.coast)))
        self.clock += STEP
        after = max(0, self.fast - self.brake * max(0, self.clock - self.coast))
        self.next = [(after - before) / STEP, 0]


def assault(i, station):
    """How long a ship needs to the gate and how long it lasts, both from the moment when the station can first hit it, how far out that is, and its speed there."""
    gate, a, b = 200, Assault(i), Side(station)
    a.leaves, torpedo = 0, next(g for g in b.guns if g["k"] == "torpedo")
    far, reach = 0, torpedo["range_m"]
    for _ in range(50):                                               # a torpedo reaches a ship that comes closer from farther away than range_m
        far = reach + a.plan(far - gate if far else reach - gate) * torpedo["burn_s"]
    torpedo["range_m"] = far
    f = Fight([a], [b], far)
    a.speed = [a.fast, 0]
    held = f.run(600)
    return a.coast + a.fast / a.brake, held, far, a.fast


def jobs():
    """One test for each ship: what its culture wants to do in a fight (universe-guide.md, section 3)."""
    others = lambda i: [x for x in SHIPS if x not in (i, "joined_ship")]
    out = []

    def say(i, job, ok, how):
        out.append(ok)
        print(f"{'OK  ' if ok else 'FAIL'} {ALL[i]['name'] if i in ALL else i:21} {job}: {how}")

    def last(i, foes, hold, **k):
        """Holds its place without shooting, then leaves from wherever everyone is by then. True if it gets away."""
        s = Side(i, fires_from=10 ** 9, **k)
        f = Fight([s], [Side(x) for x in foes], 2500)
        f.run(hold)
        if s.state != "fights":
            return False
        s.flee = True
        f.run(120)
        return s.state == "left" and f.t > hold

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
        f = Fight([a], [b], 2500)
        f.run(25)
        lost = 1 - max(0, b.hull + b.shield) / (b.hull_full + b.full)
        a.flee = True
        if b.state == "fights":
            f.run(60)
        n += [lost] if a.state in ("left", "fights") and a.hull > a.hull_full * .25 else []
    say("selvane_ship", "strikes once from hiding and is gone in under a minute", len(n) >= 9 and sum(n) / len(n) > .25, f"away from {len(n)} of 11, and took {sum(n) / max(1, len(n)):.0%} of their strength on average")
    runs = {x: assault(x, "stelk_station") for x in SHIPS[:-1]}
    rank = sorted(runs, key=lambda x: runs[x][1], reverse=True)
    there, held, far, fast = runs["brannoc_ship"]
    say("brannoc_ship", "goes through the gate of the strongest station first", rank[0] == "brannoc_ship" and held > there + 20,
        f"comes in range {far / 1000:.1f} km out at {fast:.0f} m/s, stands at the gate after {there:.0f} s, and lasts under fire for " + ", ".join(f"{runs[x][1]:.0f} s ({x.split('_')[0]})" for x in rank[:4]))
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
