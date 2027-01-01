"""One list of clip names per kind of asset, so a game wires up a kind once and every culture's asset just works.

    python tools/clips.py                    checks every asset: exit code 1 if one lacks a clip that its kind must have
    python tools/clips.py --fix              gives every asset the names and clips of its kind, then writes animations.json for the game
    python tools/clips.py --fix <file> ...   only these

Run --fix after building or exporting an asset, then zfight.py --fix. Both can run again and again without harm.
A culture shows in how a clip moves, never in what it is called. Clips outside the list are extras: a game may use them, never rely on them.
"""
import glob
import json
import math
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clips_own  # noqa: E402
from check_set import load, values  # noqa: E402
from zfight import save  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BODY = "Idle Walk Run Turn_L Turn_R Sit Seated Stand_Up Console Talk Greeting Aim Hit Fall Blink Mouth_Talk".split()
# What a person can also do once retarget.py has been run on them. Whoever has one of these must have them all.
MOVES = "Crouch Pick_Up Press Climb Lying Guard Strike_Light Strike_Heavy Block Dodge Stagger Shoot Crouch_Aim Crouch_Shoot Float Push_Off Catch_Grip Land " \
        "Talk_Firm Listen Draw Put_Away Melee_Guard Melee_Light Melee_Heavy Melee_Guard_2H Melee_Light_2H Melee_Heavy_2H Melee_Draw Melee_Put_Away Carry Carry_Walk Scan Treat".split()
# What children never do: fight, hold a weapon, or be a target.
FIGHT = "Aim Hit Guard Strike_Light Strike_Heavy Block Dodge Shoot Crouch_Aim Crouch_Shoot Draw Put_Away Melee_Guard Melee_Light Melee_Heavy Melee_Guard_2H Melee_Light_2H " \
        "Melee_Heavy_2H Melee_Draw Melee_Put_Away".split()
SHIP = "Idle Drive_Ignite FTL_Charge Weapons_Deploy BayDoor_01_Open Airlock_01_Open Airlock_02_Open".split()
# kind: clips that every asset of the kind has. Where there are more doors, berths or airlocks, they count on: _02, _03 ...
MUST = {
    "ship": SHIP, "damaged ship": SHIP, "wreck": [],
    "small craft": "Drive_Ignite Gear_Deploy Hatch_Open".split(),
    "civilian ship": "Idle Drive_Ignite FTL_Charge Airlock_01_Open Airlock_01_Inner_Open".split(),
    "station": "Idle Berth_01_Clamps_Close Berth_02_Clamps_Close Berth_01_Gangway_Extend Berth_02_Gangway_Extend Berth_01_Service_Extend Berth_02_Service_Extend".split(),
    "bridge": "Door_01_Open Shutters_Close".split(),
    "engine room": "Door_01_Open Core_Idle Core_Charge Core_Shutdown Core_Breach_Warning".split(),
    "medical bay": "Door_01_Open Scanner_Sweep".split(),
    "hallways": "Door_02_Open Lift_01_Door_Open".split(), "transporter room": ["Transporter_Energize"],
    "briefing room": ["Hologram_Off"], "security room": "Cell_01_Open Weapons_Open".split(),
    "officer quarters": "Bedroom_Door_Open Shutters_Close".split(), "crew quarters": "Bunk_01_Open Shutters_Close".split(),
    "science lab": "Shutters_Close Furnace_Open Drawer_Open".split(), "commons": [], "cargo bay": "Crane_Travel Crane_Cross Crane_Lower Hoist_Raise".split(),
    "airlock room": [],                                                # each has the inner doors of the airlocks it holds
    "person": BODY, "child": [c for c in BODY if c not in FIGHT], "spacesuit": BODY + "EVA_Float EVA_Walk EVA_Reach Visor_Close".split(),
    "helper": "Idle Walk Turn_L Turn_R Greeting Work".split(),
    "ranged weapon": ["Reload"], "melee weapon": ["Deploy"], "scanner": ["Scan"],
    "mining tool": ["Work"], "container": ["Open"],
    "satellite": ["Idle"], "beacon": ["Idle"], "derelict": ["Idle"], "explosion": ["Explode"],
}
LOOPS = re.compile(r"^(Idle|Walk|Run|Console|Talk|Seated|Crouch|Crouch_Aim|Lying|Guard|Climb|Talk_Firm|Listen|Melee_Guard|Melee_Guard_2H|Carry|Carry_Walk|Treat|Float|EVA_Float|EVA_Walk|EVA_Work|Work|Rest|Docked|Blink|Mouth_Talk|Core_Idle|Core_Breach_Warning|Scanner_Sweep)$")
HELD = {
    "ranged weapon": "bolt_thrower longreach long_guarantor last_clause crank_thrower flare_rifle long_answer line_launcher long_line lance_carbine plumbline distant_courtesy quiet_word",
    "melee weapon": "shock_baton stay surety_cane kept_edge furrow_staff icebreaker_spade threshold hook_staff reed_guard compliance_rod two_halves settling_hand last_word",
    "scanner": "salvage_reader fieldglass assay_glass fair_reading threefold_tester breathfinder plain_hearing survey_frame open_leaf inspection_set proving_slate discerner patient_ear",
    "mining tool": "hand_drill mining_beam ore_collector mining_drone survey_stake",
}
HELD = {f: k for k, v in HELD.items() for f in v.split()}
SPACE = r"(Idle_\w+|Derelict_Idle|Beacon_Pulse|Dish_Turn|Dish_Sweep|Horn_Sweep|Sweep|Listen|Drum_Index|Scanner_Turn|Relay|Relay_Track|Welcome_Glow)"
N = r"(\d\d)"
# kind: what a clip is called before and after. Two clips that get the same name become one.
NAMES = {
    "ship": [(r"(Idle_\w+|Drive_Idle|ThrottleIdle|Survey_Idle|GuideLights_Idle|SearchlightSweep|WatchLamp_Sweep|Tractor_Spin)", "Idle"),
             (r"BayDoor_(Open|P_Open)", "BayDoor_01_Open"), ("BayDoor_S_Open", "BayDoor_02_Open"), ("(Bay)?Clamps_Close", "BayClamps_01_Close")],
    "station": [(r"(YardIdle|Harbor_Idle|Station_Idle|Idle_Observatory|SearchlightSweep|Beacon_Sweep)", "Idle"),
                (rf"Berth_{N}_Clamps", r"Berth_\1_Clamps_Close"), (rf"(?:Craft)?Bay_{N}_Clamps", r"BayClamps_\1_Close"),
                (rf"Berth_{N}_Gangway(?:_[PS])?(?:_Extend)?", r"Berth_\1_Gangway_Extend"), (rf"Gangway_{N}_Extend", r"Berth_\1_Gangway_Extend"),
                (rf"Berth_{N}_(?:Service|ServiceArms?|ServiceBoom|Arms)", r"Berth_\1_Service_Extend"), (rf"ServiceArm_{N}_Swing", r"Berth_\1_Service_Extend"),
                (rf"Berth_{N}_(?:Door|Hatch_Open)", r"Berth_\1_Door_Open"), (rf"(?:Craft)?Bay_{N}_(?:Door|Open|Door_Open)", r"BayDoor_\1_Open"), ("BayDoor_Open", "BayDoor_01_Open")],
    "bridge": [("(Aft|Bridge|Pressure)?Door_Open", "Door_01_Open"), ("(Visor_Shutters_Close|Shade_Close|GlareScreens_Tilt)", "Shutters_Close"), ("Quorum_Think", "Idle"),
               (rf"Chair_{N}_Turn", r"Seat_\1_Turn")],
    "engine room": [("(EngineRoom)?Door_Open", "Door_01_Open")],
    "medical bay": [("(MedicalBay)?Door_Open", "Door_01_Open"), ("(IsolationDoor|CellDoor|Isolation|ClosedRoom|QuietDoor)_Open", "Isolation_Door_Open")],
    "person": [("Voice_Talk", "Mouth_Talk")], "helper": [("Move", "Walk"), ("Greet", "Greeting")],
    "ranged weapon": [("(Cell_Eject|Cell_Swap|Hopper_Release|Spool_Eject|Crank_Turn|Shroud_Open|Drum_Cycle)", "Reload")],
    "melee weapon": [("(Blade_Extend|Fork_Deploy|Brace_Fold|Head_Unfold|Weight_Slide|Staff_Extend|Rod_Extend|Halves_Join|Hand_Close)", "Deploy")],
    "scanner": [("(Antenna_Open|Sensor_Open|Assay_Run|Probe_Extend|Dial_Search|Strike_Test|Frame_Open|Tag_Print)", "Scan")],
    "satellite": [(SPACE, "Idle"), ("(Blades|Cover|Cache)_Open", "Deploy")],
}
NAMES["damaged ship"], NAMES["spacesuit"], NAMES["beacon"], NAMES["derelict"] = NAMES["ship"], NAMES["person"], NAMES["satellite"], NAMES["satellite"]
NAMES["child"] = NAMES["person"]
BACKWARD = {"bridge": {"Shutters_Open": "Shutters_Close", "WindowShutter_Open": "Shutters_Close"}}      # played the other way around, and open to begin with
GONE = {"person": ["Idle_Original"], "child": FIGHT}


def must(kind, names):
    """The clips that an asset of this kind needs, given the names of those it has."""
    return MUST[kind] + ([c for c in MOVES if kind == "person" or c not in FIGHT] if kind in ("person", "child") and any(c in names for c in MOVES) else [])


def kind_of(path):
    d, f = os.path.split(os.path.relpath(path, ROOT).replace("\\", "/")[:-4])
    top, _, place = d.partition("/")
    if re.search(r"_LOD\d$", f):                                       # a lighter version: lod.py sees to those
        return None
    if place.startswith("people-kit"):
        return "person" if f.endswith("_kit") else None
    if place in ("crew", "civilians"):
        return "child" if f.endswith("_child") else "person"
    if place == "damage" or f.endswith(("_damaged", "_derelict")):
        return "damaged ship" if f.endswith("_damaged") and top != "civilian-ships" else "wreck"
    if place == "space":
        return "satellite" if f.startswith("satellite") else f if f in ("beacon", "derelict") else None
    if place == "explosions":
        return "explosion"
    if place == "containers":
        return "container"
    if f in HELD:
        return HELD[f]
    if place:
        return None
    for end, k in (("_bridge", "bridge"), ("_engine_room", "engine room"), ("_medical_bay", "medical bay"), ("_hallways", "hallways"), ("_transporter", "transporter room"), ("_ward", "medical bay"), ("_briefing", "briefing room"), ("_security", "security room"), ("_officer_quarters", "officer quarters"), ("_crew_quarters", "crew quarters"), ("_science_lab", "science lab"), ("_commons", "commons"), ("_cargo", "cargo bay"), ("_eva", "spacesuit"), ("_small", "helper"),
                   ("_crew", "person"), ("_civilian", "person")):
        if f.endswith(end):
            return k
    if "airlock" in f:
        return "airlock room"
    from showcase.data import SETS
    for s in SETS:
        if s[0] == top and f in s[8]:
            return ("ship", "small craft", "station")[list(s[8]).index(f)]
    return "civilian ship" if top == "civilian-ships" and f != "cargo_unit" else None


# rotations as x, y, z, w
def mul(a, b):
    a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float))
    x, y, z, w = np.moveaxis(a, -1, 0)
    X, Y, Z, W = np.moveaxis(b, -1, 0)
    return np.stack([w * X + x * W + y * Z - z * Y, w * Y - x * Z + y * W + z * X, w * Z + x * Y - y * X + z * W, w * W - x * X - y * Y - z * Z], -1)


inv = lambda q: np.asarray(q, float) * (-1, -1, -1, 1)
turn = lambda axis, a: np.append(np.array(axis, float) / np.linalg.norm(axis) * math.sin(a / 2), math.cos(a / 2))
spin = lambda q, v: mul(mul(q, np.concatenate([np.asarray(v, float), np.zeros(np.shape(v)[:-1] + (1,))], -1)), inv(q))[..., :3]
REST = {"translation": (0, 0, 0), "rotation": (0, 0, 0, 1), "scale": (1, 1, 1)}


class Model:
    def __init__(self, path):
        self.path = path
        self.j, blob = load(path)
        self.blob, self.changed = bytearray(blob), False
        self.nodes, self.clips = self.j["nodes"], self.j.setdefault("animations", [])
        self.at = {n.get("name", str(i)): i for i, n in enumerate(self.nodes)}

    def names(self):
        return [a["name"] for a in self.clips]

    def clip(self, name):
        return next((a for a in self.clips if a["name"] == name), None)

    def rest(self, node, path):
        return np.array(self.nodes[node].get(path, REST[path]), float) if path in REST else None

    def store(self, V, kind):
        V = np.asarray(V, "<f4")
        self.blob += b"\0" * (-len(self.blob) % 4)
        self.j["bufferViews"].append(dict(buffer=0, byteOffset=len(self.blob), byteLength=V.nbytes))
        self.blob += V.tobytes()
        self.j["buffers"][0]["byteLength"] = len(self.blob)
        a = dict(bufferView=len(self.j["bufferViews"]) - 1, componentType=5126, count=V.size if kind == "SCALAR" else len(V), type=kind)
        if kind == "SCALAR":
            a["min"], a["max"] = [float(V.min())], [float(V.max())]
        self.j["accessors"].append(a)
        return len(self.j["accessors"]) - 1

    def tracks(self, name):
        """{(node, what it moves): (times, values, how it goes from one to the next)}"""
        a, out = self.clip(name), {}
        for c in a["channels"]:
            s = a["samplers"][c["sampler"]]
            assert s.get("interpolation", "LINEAR") != "CUBICSPLINE", f"{self.path} {name}: export with sampled, not curved, keys"
            out[c["target"]["node"], c["target"]["path"]] = values(self.j, self.blob, s["input"]).ravel().astype(float), values(self.j, self.blob, s["output"]).astype(float), s.get("interpolation", "LINEAR")
        return out

    def write(self, name, tracks):
        a, times = dict(name=name, channels=[], samplers=[]), {}
        for (node, path), (T, V, how) in tracks.items():
            k = np.asarray(T, "<f4").tobytes()
            if k not in times:
                times[k] = self.store(T, "SCALAR")
            a["channels"].append(dict(sampler=len(a["samplers"]), target=dict(node=node, path=path)))
            a["samplers"].append(dict(input=times[k], output=self.store(np.ravel(V) if path == "weights" else V, "SCALAR" if path == "weights" else "VEC4" if path == "rotation" else "VEC3"), interpolation=how))
        self.clips[:] = [c for c in self.clips if c["name"] != name] + [a]
        self.changed = True

    def drop(self, name):
        self.clips[:] = [c for c in self.clips if c["name"] != name]
        self.changed = True

    def save(self):
        if self.changed:
            if not self.clips:
                del self.j["animations"]
            save(self.path, self.j, self.blob)


def rename(m, kind):
    for name in m.names():
        if name in GONE.get(kind, []):
            m.drop(name)
            continue
        if name in BACKWARD.get(kind, {}):
            t = m.tracks(name)
            end = max(T[-1] for T, _, _ in t.values())
            new = {}
            for (node, path), (T, V, how) in t.items():
                new[node, path] = (end - T)[::-1], V[::-1], how
                m.nodes[node][path] = [float(x) for x in V[-1]]                        # open while nothing plays
            m.drop(name)
            m.write(BACKWARD[kind][name], new)
            continue
        for old, new in NAMES.get(kind, []):
            hit = re.fullmatch(old, name)
            if hit:
                to = hit.expand(new)
                if to == name:
                    break
                a, b = m.clip(name), m.clip(to)
                if b is None:
                    a["name"] = to
                else:                                                  # both sides of one thing: play as one
                    b["channels"] += [dict(c, sampler=c["sampler"] + len(b["samplers"])) for c in a["channels"]]
                    b["samplers"] += a["samplers"]
                    m.clips.remove(a)
                m.changed = True
                break


def sample(T, V, t, turning):
    i = np.clip(np.searchsorted(T, t, side="right") - 1, 0, max(0, len(T) - 2))
    if len(T) < 2:
        return np.repeat(V[:1], len(t), 0)
    f = np.clip((t - T[i]) / np.maximum(T[i + 1] - T[i], 1e-9), 0, 1)[:, None]
    a, b = V[i], V[i + 1]
    if turning:
        b = np.where((a * b).sum(1, keepdims=True) < 0, -b, b)
    v = a + (b - a) * f
    return v / np.linalg.norm(v, axis=1, keepdims=True) if turning else v


def borrow(m, other, name, part=1.0):
    """The same clip from a model with the same parts, moved to where this one's parts sit. False if too few of the parts are here."""
    out, all_ = {}, other.tracks(name)
    for (node, path), (T, V, how) in all_.items():
        here = m.at.get(other.nodes[node]["name"])
        if here is None or path == "weights":
            continue
        a, b = other.rest(node, path), m.rest(here, path)
        if path == "translation":
            size = np.linalg.norm(b) / np.linalg.norm(a) if np.linalg.norm(a) > .05 and len(m.j.get("skins", [])) else 1
            V = b + (V - a) * size
        elif path == "rotation":
            V = mul(mul(b, inv(a)), V)
        else:
            V = V * b / np.where(np.abs(a) < 1e-9, 1, a)
        out[here, path] = T, V, how
    if len(out) < part * len(all_) or not out:
        return False
    m.write(name, out)
    return True


def seated(m):
    """Sitting still: the end of Sit, breathing like Idle."""
    sit, idle, out = m.tracks("Sit"), m.tracks("Idle"), {}
    end = max(T[-1] for T, _, _ in idle.values())
    t = np.linspace(0, end, max(2, round(end * 30) + 1))
    for (node, path), (T, V, _) in sit.items():
        still = np.repeat(V[-1:], len(t), 0)
        if path == "rotation" and (node, path) in idle and re.search(r"spine|chest|neck|head|tail|ear", m.nodes[node]["name"], re.I):
            v = sample(*idle[node, path][:2], t, True)
            still = mul(still, mul(inv(v[:1]), v))
        out[node, path] = t, still, "LINEAR"
    m.write("Seated", out)


def drift(m, whole_turn):
    """Weightless: a slow tumble, or for something that holds its place, a small sway. Moves everything below the root together."""
    root = m.j["scenes"][m.j.get("scene", 0)]["nodes"][0]
    end = 90 if whole_turn else 16
    t, out = np.linspace(0, end, 49), {}
    q = np.array([mul(turn((.3, 1, .15), 2 * math.pi * s / end), turn((1, 0, 0), 0)) if whole_turn else
                  mul(turn((0, 1, 0), math.radians(2.5) * math.sin(2 * math.pi * s / end)), turn((1, 0, .4), math.radians(1.5) * math.sin(4 * math.pi * s / end))) for s in t])
    for c in m.nodes[root]["children"]:
        out[c, "rotation"] = t, mul(q, m.rest(c, "rotation")), "LINEAR"
        out[c, "translation"] = t, spin(q, m.rest(c, "translation")), "LINEAR"
    m.write("Idle", out)


def push(m, name, moves, seconds=1.6):
    """moves: {part: (dx, dy, dz)}, how far each part slides out from where it rests. They start one after another."""
    out, late = {}, .5 / max(1, len(moves) - 1)
    for i, (part, d) in enumerate(moves.items()):
        s = np.linspace(0, 1, 25)
        t = np.append(0, i * late + s * seconds)
        s = np.append(0, s * s * (3 - 2 * s))
        out[m.at[part], "translation"] = t, m.rest(m.at[part], "translation") + s[:, None] * np.array(d, float), "LINEAR"
    m.write(name, out)


def model_like(path, kind):
    """Models of the same species, or the undamaged ship, to borrow clips from."""
    d, f = os.path.split(path)
    if kind == "damaged ship":
        return [os.path.join(os.path.dirname(d), f.replace("_damaged", ""))]
    top = os.path.join(ROOT, os.path.relpath(path, ROOT).replace("\\", "/").split("/")[0])
    first = f.split("_")[0]
    return sorted(g for g in glob.glob(top + "/*_crew.glb") + glob.glob(top + "/crew/*.glb") if g != path and (first in os.path.basename(g) or first in ("human", "joined")))


def fix(path):
    kind = kind_of(path)
    if kind is None:
        return
    m = Model(path)
    rename(m, kind)
    lack = lambda: [c for c in must(kind, m.names()) if c not in m.names()]
    if kind in ("person", "child", "spacesuit") and "Seated" in lack() and "Sit" in m.names():
        seated(m)
    if kind in ("person", "child", "spacesuit", "damaged ship") and (kind == "damaged ship" or lack()):
        for g in model_like(path, kind):
            other = Model(g)
            for c in [x["name"] for x in other.clips] if kind == "damaged ship" else lack():
                if c in other.names() and c not in m.names() and c not in ("Blink", "Mouth_Talk"):
                    borrow(m, other, c, .5)
    ship = Model(model_like(path, kind)[0]) if kind == "damaged ship" else m
    if os.path.basename(path) == "open_horizon_damaged.glb":
        for n in ("Center", "Port", "Starboard"):
            clips_own.graft(m, ship, "MainEngineGlow_" + n)
        if "Drive_Ignite" in lack():
            borrow(m, ship, "Drive_Ignite")
    if kind == "damaged ship" and lack():
        clips_own.flat_borrow(m, ship, mul, inv, spin)
    if kind in ("satellite", "derelict") and "Idle" in lack():
        drift(m, kind == "derelict")
    if lack():
        clips_own.own(m, kind, ship, (push, turn, mul, spin))
    m.save()


def models():
    return sorted(p.replace("\\", "/") for p in glob.glob(ROOT.replace("\\", "/") + "/**/*.glb", recursive=True) if "/downloads/" not in p.replace("\\", "/") and "/parts/" not in p.replace("\\", "/"))


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    files = [os.path.abspath(x).replace("\\", "/") for x in a] or models()
    if "--fix" in sys.argv:
        order = ["ship", "person"]                                     # those that others borrow from come first
        for p in sorted(files, key=lambda p: (order.index(kind_of(p)) if kind_of(p) in order else 9, "/civilians/" in p, p)):
            fix(p)
    bad, index, still = 0, {}, 0
    for p in files:
        kind = kind_of(p)
        if kind is None:
            continue
        j, blob = load(p)
        clips, need = {}, must(kind, [c["name"] for c in j.get("animations", [])])
        still += kind == "person" and need == BODY
        for c in j.get("animations", []):
            long = max(float(j["accessors"][s["input"]]["max"][0]) for s in c["samplers"])
            clips[c["name"]] = dict(seconds=round(long, 2), loops=bool(LOOPS.match(c["name"])), extra=c["name"] not in need and not re.sub(r"\d\d", "01", c["name"]) in need)
        miss = [c for c in need if c not in clips]
        if miss:
            bad += 1
            print(f"MISSING {os.path.relpath(p, ROOT)} ({kind}): {', '.join(miss)}")
        index[os.path.relpath(p, ROOT).replace("\\", "/")] = dict(kind=kind, clips=clips)
    if not a and "--fix" in sys.argv:
        with open(os.path.join(ROOT, "animations.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(dict(every_asset_of_a_kind_has=MUST, remade_people_also_have=MOVES, assets=index), f, indent=1)
    if still:
        print(f"{still} people lack the MOVES: run retarget.py on them")
    print(f"CLIPS {bad} of {len(index)} assets lack a clip")
    sys.exit(bad > 0)


if __name__ == "__main__":
    main()
