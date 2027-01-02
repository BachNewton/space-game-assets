"""The catalog: our inventory, with one entry for every thing there is for the game. catalog/README.md explains it.

    python tools/catalog.py                    builds catalog/catalog.json and checks everything, the stories in stories/old-form too
    python tools/catalog.py --check            only checks; writes nothing
    python tools/catalog.py --new <kind> <id>  starts a new entry with every field that its kind needs
    python tools/catalog.py --show <id>        prints one finished entry

People write catalog/entries/<kind>/<id>.json: names, text and choices. This script never changes those files. It measures the models
(size, markers, clips), works out the values that follow from catalog/balance.json, finds the files that belong together, and puts it all
in catalog.json. What it measured is remembered in catalog/.cache.json, so after a change only that model is read again.
A model that is missing or half written keeps its last measurements until it is back. Exit code 1 if there is a PROBLEM. Needs only Python.
"""
import json
import math
import os
import re
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lore  # noqa: E402
import lore_told  # noqa: E402
import performance  # noqa: E402
import story_check  # noqa: E402
import world_facts  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.path.join(ROOT, "catalog")
STORIES = os.path.join(ROOT, "stories", "old-form")          # conversations, quests and scenes that wait to be written as scripts. They are checked against the catalog, and aren't in it
OUT, CACHE, VERSIONS = os.path.join(HOME, "catalog.json"), os.path.join(HOME, ".cache.json"), os.path.join(HOME, "versions.json")
MEASURED = ("size_m", "center_m", "collision_m3", "triangles", "markers", "clips")
MEASURE = 5                                              # raise it when measure() changes, so that every model is read again
SKIP = {".git", ".github", "tools", "downloads", "catalog", "renders", "video", "raw", "parts", "clothes", "officer-base", "ground", "materials", "sky", "__pycache__"}
NOT_ALONE = re.compile(r"_LOD\d\.glb$|_hallways\.glb$|_sections\.glb$|_shield\.glb$|/effects/|/damage/|_damaged\.glb$|/people-kit/field/")
# a culture's pictures by kind, for an entry that doesn't name its own; {n} is the number at the end of the id
PICTURES = {"starship": "1_hero", "shuttlecraft": "6_craft", "station": "15_station_hero", "beacon": "34_beacon", "satellite": "35_satellites", "derelict": "33_derelict", "system": "25_system",
            "capital": "50_capital_orbit", "spacesuit": "22_eva_front", "ranged_weapon": "19_equipment", "melee_weapon": "19_equipment", "scanner": "19_equipment", "tool": "19_equipment",
            "people_kit": "67_people_crew", "clothing": "67_people_crew"}
ROOM_PICTURES = {"bridge": "12_bridge_wide", "engine_room": "62_engine_room", "medical_bay": "64_medical_bay", "airlock": "28_airlock_inside", "briefing": "20_briefing_door", "security": "21_security_door", "officer_quarters": "22_officer_living", "crew_quarters": "23_crew_door", "transporter": "26_transporter_door",
                 "science_lab": "37_science_lab_door", "commons": "38_commons_garden", "cargo": "39_cargo_bay_door"}
# Which way a marker's own +Z points (that is -Y in Blender). +Y is up. Only kinds on which the guides or all of today's models agree
MARKERS = {"axis": [0, 0, 1], "up": [0, 1, 0], "kinds": {
    "Port": "straight out of the docking collar", "PortMedium": "straight out of the docking collar", "PortLarge": "straight out of the docking collar", "Airlock": "out of the ship",
    "Escape": "out of the hatch", "Muzzle": "the way it fires", "Launcher": "out of the tube", "Tractor": "along the pull line, away from the ship", "RCS": "along the exhaust, so it pushes the other way",
    "Main": "along the exhaust, so it pushes the other way", "Sensor": "the way it looks", "Lamp_L": "along the light", "Lamp_R": "along the light", "Pad": "the way the craft's nose points when parked",
    "BayApproach": "along the flight path into the bay", "LandingPath": "the way the craft's nose points", "Dock_Approach": "the way the docking craft's front points", "Dock_Hold": "the way the docking craft's front points",
    "Dock_Rest": "the way the docking craft's front points", "Seat": "the way the seated person faces", "Stand": "the way the standing person faces", "Ship_Origin": "the way the ship's front points"}}
problems, notes = [], []


def problem(what, text):
    problems.append(f"{what}: {text}")


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path, text):
    """Whole or not at all, and only if it changed."""
    if os.path.exists(path) and open(path, encoding="utf-8").read() == text:
        return False
    with open(path + ".new", "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(path + ".new", path)
    return True


# ================================================================ measuring a model
def matrix(n):
    """4 x 4 as rows, from a glTF node."""
    if "matrix" in n:
        m = n["matrix"]
        return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
    (x, y, z, w), (a, b, c), t = n.get("rotation", (0, 0, 0, 1)), n.get("scale", (1, 1, 1)), n.get("translation", (0, 0, 0))
    return [[(1 - 2 * (y * y + z * z)) * a, 2 * (x * y - z * w) * b, 2 * (x * z + y * w) * c, t[0]], [2 * (x * y + z * w) * a, (1 - 2 * (x * x + z * z)) * b, 2 * (y * z - x * w) * c, t[1]],
            [2 * (x * z - y * w) * a, 2 * (y * z + x * w) * b, (1 - 2 * (x * x + y * y)) * c, t[2]], [0, 0, 0, 1]]


times = lambda A, B: [[sum(A[r][k] * B[k][c] for k in range(4)) for c in range(4)] for r in range(4)]
move = lambda A, p: [A[r][0] * p[0] + A[r][1] * p[1] + A[r][2] * p[2] + A[r][3] for r in range(3)]


def numbers(j, blob, i):
    a = j["accessors"][i]
    v, (code, size) = j["bufferViews"][a["bufferView"]], {5121: ("B", 1), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}[a["componentType"]]
    wide = {"SCALAR": 1, "VEC3": 3}[a["type"]]
    step, at = v.get("byteStride", size * wide), v.get("byteOffset", 0) + a.get("byteOffset", 0)
    rows = [struct.unpack_from(f"<{wide}{code}", blob, at + k * step) for k in range(a["count"])]
    return rows if wide > 1 else [r[0] for r in rows]


def turned(M):
    """Which way a node is turned: a quaternion x, y, z, w without its size. +Z is kept exactly, also in a mirrored or squeezed node."""
    unit = lambda v: [x / (math.hypot(*v) or 1) for x in v]
    cross = lambda a, b: [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    z = unit([M[r][2] for r in range(3)])
    x = unit(cross([M[r][1] for r in range(3)], z))
    y = cross(z, x)
    R = [[x[r], y[r], z[r]] for r in range(3)]
    k = [R[0][0] - R[1][1] - R[2][2], R[1][1] - R[0][0] - R[2][2], R[2][2] - R[0][0] - R[1][1], R[0][0] + R[1][1] + R[2][2]]
    i = max(range(4), key=k.__getitem__)                                            # the largest part first, so that nothing is divided by almost zero
    big = math.sqrt(max(0, k[i] + 1)) / 2
    if i == 3:
        q = [(R[2][1] - R[1][2]) / (4 * big), (R[0][2] - R[2][0]) / (4 * big), (R[1][0] - R[0][1]) / (4 * big), big]
    else:
        a, b = (i + 1) % 3, (i + 2) % 3
        q = [0, 0, 0, (R[b][a] - R[a][b]) / (4 * big)]
        q[i], q[a], q[b] = big, (R[a][i] + R[i][a]) / (4 * big), (R[b][i] + R[i][b]) / (4 * big)
    return [round(-v if q[3] < 0 else v, 4) + 0.0 for v in q]


def ahead(q):
    """Where +Z of a marker points."""
    x, y, z, w = q
    return [2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)]


def solid(j, blob, mesh, M):
    """Volume of a convex collision piece."""
    total = 0
    for pr in j["meshes"][mesh]["primitives"]:
        if "indices" not in pr:
            continue
        P, I = [move(M, p) for p in numbers(j, blob, pr["attributes"]["POSITION"])], numbers(j, blob, pr["indices"])
        o = [sum(p[k] for p in P) / len(P) for k in range(3)]
        for t in range(0, len(I) - 2, 3):
            a, b, c = ([P[I[t + q]][k] - o[k] for k in range(3)] for q in range(3))
            total += a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])
    return abs(total) / 6


def loops(name, known={}):
    if "rule" not in known:
        try:
            text = open(os.path.join(ROOT, "tools", "clips.py"), encoding="utf-8").read()
            known["rule"] = re.compile(re.search(r'^LOOPS = re\.compile\(r"(.+)"\)', text, re.M).group(1))
        except (OSError, AttributeError, re.error):
            known["rule"] = re.compile(r"^(Idle|Walk|Run|Talk|Seated)$")
            notes.append("tools/clips.py no longer says which clips loop where this script looks for it (LOOPS)")
    return bool(known["rule"].match(name))


def measure(path):
    with open(path, "rb") as f:
        head = f.read(20)
        if head[:4] != b"glTF":
            raise ValueError("not a glTF binary")
        j = json.loads(f.read(struct.unpack("<I", head[12:16])[0]))
        nodes, where = j.get("nodes", []), {}
        stack = [(i, None) for i in j.get("scenes", [{"nodes": []}])[j.get("scene", 0)].get("nodes", [])]
        roots = {i for i, _ in stack}
        while stack:
            i, up = stack.pop()
            where[i] = matrix(nodes[i]) if up is None else times(up, matrix(nodes[i]))
            stack += [(c, where[i]) for c in nodes[i].get("children", [])]
        bones = {b for s in j.get("skins", []) for b in s["joints"]}
        lo, hi, volume, blob, markers, triangles = [1e18] * 3, [-1e18] * 3, 0, None, {}, 0
        for i, M in where.items():
            n, name = nodes[i], nodes[i].get("name", "")
            if "mesh" not in n:
                if i not in bones and name and not (i in roots and n.get("children") and not re.search(r"_\d\d$", name)) and "." not in name:
                    markers[name] = {"position": [round(M[r][3], 3) + 0.0 for r in range(3)], "rotation": turned(M)}
                continue
            if name.startswith("Collision"):
                if blob is None:
                    f.seek(20 + struct.unpack("<I", head[12:16])[0] + 8)
                    blob = f.read()
                volume += solid(j, blob, n["mesh"], M)
                continue
            if re.match(r"Trigger_|BayField_", name) or re.search(r"_?LOD[123]", name):
                continue
            for pr in j["meshes"][n["mesh"]]["primitives"]:
                a = j["accessors"][pr["attributes"]["POSITION"]]
                triangles += (j["accessors"][pr["indices"]]["count"] if "indices" in pr else a["count"]) // 3
                for c in range(8):
                    p = [a["max" if c >> k & 1 else "min"][k] for k in range(3)]
                    p = p if "skin" in n else move(M, p)
                    lo, hi = [min(x, y) for x, y in zip(lo, p)], [max(x, y) for x, y in zip(hi, p)]
    clips = {}
    for a in j.get("animations", []):
        seconds = max((j["accessors"][s["input"]].get("max", [0])[0] for s in a["samplers"]), default=0)
        clips[a.get("name", "")] = {"seconds": round(seconds, 2), "loop": loops(a.get("name", ""))}
    out = {"triangles": triangles, "markers": dict(sorted(markers.items())), "clips": dict(sorted(clips.items()))}
    if triangles:
        out["size_m"] = {k: round(hi[i] - lo[i], 3) for i, k in enumerate(("width", "height", "length"))}
        out["center_m"] = [round((hi[i] + lo[i]) / 2, 3) + 0.0 for i in range(3)]
    if volume:
        out["collision_m3"] = round(volume, 4 if volume < 10 else 0)
    return out


class Models:
    """Measurements, remembered between runs by size and time of the file."""
    def __init__(self, last):
        self.last, self.read = last, 0
        try:
            c = read_json(CACHE)
            self.known = c["models"] if c.get("version") == MEASURE else {}
        except (OSError, ValueError, KeyError):
            self.known = {}
        self.here = {os.path.relpath(os.path.join(a, f), ROOT).replace(os.sep, "/") for a, f in walk(".glb")}

    def get(self, rel, who):
        path, old = os.path.join(ROOT, rel), self.known.get(rel)
        for attempt in range(3):
            try:
                s = os.stat(path)
                stamp = [s.st_size, int(s.st_mtime)]
                if old and old["stamp"] == stamp:
                    return old["is"]
                got = measure(path)
                self.read, self.known[rel] = self.read + 1, {"stamp": stamp, "is": got}
                return got
            except FileNotFoundError:
                break
            except (ValueError, KeyError, IndexError, struct.error, OSError):           # being written right now
                time.sleep(.4)
        else:
            notes.append(f"{who}: {rel} can't be read yet, as if somebody is writing it. Its last measurements stay")
            return self.last.get(rel) or (old or {}).get("is") or {}
        if self.here:
            problem(who, f"{rel} doesn't exist. Correct the path, or set the state to planned")
        return self.last.get(rel) or (old or {}).get("is") or {}

    def save(self):
        write_json(CACHE, json.dumps({"version": MEASURE, "models": {k: self.known[k] for k in sorted(self.known)}}))


def walk(end):
    for a, ds, fs in os.walk(ROOT):
        ds[:] = sorted(d for d in ds if d not in SKIP)
        for f in sorted(fs):
            if f.endswith(end):
                yield a, f


# ================================================================ schemas: the part of JSON Schema that ours use
def schema_of(name):
    return read_json(next((p for p in (os.path.join(h, "schema", name) for h in (HOME, STORIES)) if os.path.exists(p)), os.path.join(HOME, "schema", name)))


def resolve(ref, home, seen={}):
    name, _, path = ref.partition("#")
    name = name or home
    if name not in seen:
        seen[name] = schema_of(name)
    s = seen[name]
    for p in path.strip("/").split("/"):
        s = s[p] if p else s
    return s, name


TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}


def fits(v, t):
    if t in ("number", "integer"):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and (t == "number" or float(v).is_integer())
    return isinstance(v, TYPES[t])


def conform(v, s, home, at="", out=None):
    out = [] if out is None else out
    if "$ref" in s:
        r, h = resolve(s["$ref"], home)
        conform(v, r, h, at, out)
    say = lambda t: out.append(f"{at or 'the entry'} {t}")
    t = s.get("type")
    if t and not any(fits(v, x) for x in ([t] if isinstance(t, str) else t)):
        say(f"must be {t if isinstance(t, str) else ' or '.join(t)}")
        return out
    if "enum" in s and v not in s["enum"]:
        say(f"is {json.dumps(v)}, but must be one of {', '.join(map(str, s['enum']))}")
    if "const" in s and v != s["const"]:
        say(f"must be {json.dumps(s['const'])}")
    if isinstance(v, str):
        if "pattern" in s and not re.search(s["pattern"], v):
            say(f"has a form that isn't allowed: {v[:60]}")
        if len(v) < s.get("minLength", 0):
            say("is missing or too short")
        if len(v) > s.get("maxLength", 1e9):
            say(f"has {len(v)} characters, and at most {s['maxLength']} are allowed")
    if fits(v, "number"):
        if v < s.get("minimum", -1e99) or v > s.get("maximum", 1e99):
            say(f"is {v}, outside {s.get('minimum', 'any')} to {s.get('maximum', 'any')}")
    if isinstance(v, list):
        if len(v) < s.get("minItems", 0):
            say(f"needs at least {s['minItems']}")
        for i, x in enumerate(v):
            conform(x, s.get("items", {}), home, f"{at}[{i}]", out)
    if isinstance(v, dict):
        props, more = s.get("properties", {}), s.get("additionalProperties", True)
        for k in s.get("required", []):
            if k not in v:
                say(f"lacks {k}")
        for k, x in v.items():
            name = f"{at}.{k}" if at else k
            if k in props:
                conform(x, props[k], home, name, out)
            elif more is False:
                out.append(f"{name} is not a field of this kind")
            elif isinstance(more, dict):
                conform(x, more, home, name, out)
    return out


def blank(s, home, key=""):
    """An empty value of the right form, for --new."""
    if "$ref" in s:
        r, h = resolve(s["$ref"], home)
        return blank(dict(r, **{k: v for k, v in s.items() if k != "$ref"}), h, key)
    t = s.get("type")
    t = t[0] if isinstance(t, list) else t
    if "const" in s or "enum" in s:
        return s.get("const", s.get("enum", [None])[0])
    if t == "object":
        return {k: blank(p, home, k) for k, p in s.get("properties", {}).items() if k in s.get("required", [])}
    return {"string": "TODO", "array": [], "number": s.get("minimum", 0), "integer": s.get("minimum", 0), "boolean": False}.get(t)


# ================================================================ values that follow from others
def r3(x):
    """Three figures are enough for any value that a person will tune."""
    if not x:
        return 0
    d = 2 - int(math.floor(math.log10(abs(x))))
    x = round(x, d)
    return int(x) if d <= 0 or float(x).is_integer() else x


def flight(a, mass, got, d):
    """How hard a ship pushes each way and how fast it can start to turn. a is what the main engines give, in m/s2.

    The thrusters together push with a share of that. Where the RCS markers sit and point decides how it is spread over the directions and
    what turns the ship, within limits. Without enough markers every direction gets the same. Mass lies evenly in the box around the ship."""
    size, mid = got.get("size_m", {}), got.get("center_m", [0, 0, 0])
    w, h, long = (size.get(k, 100) for k in ("width", "height", "length"))
    marks = lambda name: [m for k, m in got.get("markers", {}).items() if re.fullmatch(name + r"_\d\d", k)]
    small, push = d["thruster_share"] * a, [([p - c for p, c in zip(m["position"], mid)], [-x for x in ahead(m["rotation"])]) for m in marks("RCS")]
    known = len(push) >= d["fewest_thrusters"]
    even = lambda x, low, high: min(high, max(low, x))
    ways = {}
    for name, k, sign in (("left", 0, 1), ("right", 0, -1), ("up", 1, 1), ("down", 1, -1), ("front", 2, 1), ("back", 2, -1)):
        ways[name] = sum(max(0, sign * f[k]) for _, f in push)
    mean = sum(ways.values()) / 6 or 1
    give = {k: small * (even(x / mean, *d["direction_limits"]) if known else 1) for k, x in ways.items()}
    main = [ahead(m["rotation"])[2] for m in marks("Main")]
    reverse, drives = sum(z > .9 for z in main), sum(z < -.9 for z in main)
    out = {"acceleration_ms2": {"forward": r3(a), "back": r3(max(give["back"], a * min(1, reverse / drives) if drives else 0)), "sideways": r3(min(give["left"], give["right"])), "up": r3(give["up"]), "down": r3(give["down"])},
           "thrust_kn": r3(a * mass), "turn": {}}
    for name, k, p, q in (("pitch", 0, h, long), ("yaw", 1, w, long), ("roll", 2, w, h)):
        inertia = (p * p + q * q) / 12                                               # for each ton
        plain = d["lever_share"] * small * max(p, q) / 2 / inertia
        i, j = (k + 1) % 3, (k + 2) % 3
        both = [sum(max(0, sign * (r[i] * f[j] - r[j] * f[i])) for r, f in push) * small / mean / inertia for sign in (1, -1)]
        x = math.degrees(even(min(both), plain * d["turn_limits"][0], plain * d["turn_limits"][1]) if known else plain)
        x /= 1 + x / d["turn_acceleration_never_above_deg_s2"]                       # small craft could spin harder than people can bear
        out["turn"][name] = {"greatest_deg_s": r3(math.sqrt(2 * x * d["full_turn_rate_after_deg"])), "acceleration_deg_s2": r3(x)}
    return out


def ship_values(e, got, files, B):
    """Everything about a ship, craft or station that follows from its size, its build and how it splits its power."""
    b, v, kind = B["ship"], e["values"], e["kind"]
    split, size = v["split"], got.get("size_m", {})
    out = {k: x for k, x in v.items() if k not in ("set",)}
    volume = v.get("volume_m3") or got.get("collision_m3", 0) * b["collision_fill"]
    if not volume:
        problem(e["id"], "has no collision shapes to measure its volume from. Write volume_m3 under values")
        volume = 1000
    mass = volume * b["tonnes_per_m3"][v["build"]]
    work = b["civilian_factor"] if kind == "civilian_ship" else 1                    # working ships aren't built to fight
    power = b["power_at_standard_mass"] * (mass / b["standard_mass_t"]) ** b["power_exponent"] * work
    points = {k: power * x / 100 for k, x in split.items()}
    at = {k: 0 for k in ("beam", "torpedo", "tractor")}
    for m in got.get("markers", {}):
        for k, w in (("beam", "Muzzle"), ("torpedo", "Launcher"), ("tractor", "Tractor")):
            at[k] += bool(re.fullmatch(w + r"_\d\d", m))
    out.update(volume_m3=r3(volume), mass_t=r3(mass), power=r3(power))
    if split.get("drive"):
        d = b["drive"]
        a = d["acceleration_ms2"] * math.sqrt(split["drive"] / d["at_split"]) * (b["standard_mass_t"] / mass) ** .25 * (d["craft_factor"] if kind == "shuttlecraft" else work)
        out["flight"] = flight(a, mass, got, d)
    if split.get("shield"):
        s = points["shield"] * b["shield_per_point"]
        out["shield"] = {"strength": r3(s), "recharge_per_s": r3(s * b["shield_recharge_share_per_s"]), "recharge_after_s": b["shield_recharge_delay_s"], "raise_s": b["shield_raise_s"]}
    h = points["hull"] * b["hull_per_point"]
    parts, core = b["sections"], ["core"]
    info = files.get("sections_data")
    if info:
        try:
            d = read_json(os.path.join(ROOT, info))["sections"]
            if not all(x.get("hull") in parts for x in d.values()):      # else each of its sections says which of the five it counts toward
                total = sum(x.get("strength", 1) for x in d.values())
                parts, core = {k: 100 * x.get("strength", 1) / total for k, x in d.items()}, [k for k, x in d.items() if x.get("core")]
        except (OSError, ValueError, KeyError, AttributeError, ZeroDivisionError):
            notes.append(f"{e['id']}: {info} can't be read yet, so its hull has the five standard sections")
    out["hull"] = {"strength": r3(h), "stops_share": b["hull_stops_share"][v["build"]], "disabled_below": r3(h * b["disabled_at_hull_share"]), "core": core,
                   "sections": {k: r3(h * x / 100) for k, x in parts.items()}}
    lacks = []
    for key, marker, per, standard in (("beam", "Muzzle", "beam_per_s_per_point", b["beam_range_m"]), ("torpedo", "Launcher", "torpedo_per_s_per_point", b["torpedo_range_m"])):
        share = points.get("beams" if key == "beam" else "torpedoes", 0)
        if not share:
            continue
        w = dict(v.get(key, {}))
        n, reach = at[key] or 1, w.get("range_m", standard)
        every = w.get("interval_s", b["beam_interval_s"])
        total = share * b[per] * math.sqrt(standard / reach)                          # reach costs strength
        w.update(mounts=n, interval_s=every, range_m=reach, damage=r3(total * every / n), per_s_all=r3(total))
        if key == "torpedo":
            go, more = b["torpedo_launch_speed_relative_ms"], b["torpedo_acceleration_ms2"]           # range_m is how far it gets before it burns out
            w.update(launch_speed_relative_ms=go, acceleration_ms2=more, burn_s=r3((math.sqrt(go * go + 2 * more * reach) - go) / more), turn_deg_s=b["torpedo_turn_deg_s"])
        out[key] = w
        if not at[key]:
            lacks.append(marker + "_01")
    if split.get("reach"):
        out["tractor"] = {"range_m": v.get("tractor_range_m", 1500), "pull_kn": r3(points["reach"] * b["pull_kn_per_point"]), "emitters": at["tractor"] or 1}
        if not at["tractor"]:
            lacks.append("Tractor_01")
    out.pop("tractor_range_m", None)
    out["seen_at_m"] = r3(b["seen_at_m"] * min(4, (mass / b["standard_mass_t"]) ** (1 / 3)) / (1 + points.get("hide", 0) / b["hide_halves_at_points"]))
    if split.get("shield") and not files.get("shield"):
        lacks.append("a shield model")
    if lacks:
        out["model_lacks"] = lacks
    for k, x in v.get("set", {}).items():
        o, *path, last = [out] + k.split(".")
        for p in path:
            o = o.setdefault(p, {})
        o[last] = x
    return out


GROUND = {"rock", "desert", "ice", "lava", "ocean", "living"}


def world_values(e, w, materials, around, planet, star):
    g, t, kind = w["gravity_g"], w["mean_temperature_c"], w["kind"]
    ground = kind in GROUND
    air = e.get("values", {}).get("air", {"living": "breathable", "desert": "thin", "ocean": "thin"}.get(kind, "none")) if ground else "none"
    hazards = [n for n, yes in (("no_air", ground and air == "none"), ("thin_air", air == "thin"), ("heat", t > 60 and ground), ("deep_cold", t < -60 and ground), ("beyond_a_suit", t > 200 and ground),
                                ("weak_gravity", ground and g < .1), ("heavy_gravity", ground and g > 1.5), ("lava", kind == "lava"), ("no_ground", not ground)) if yes]
    out = {"world_kind": kind, "around": around, "air": air, "gravity_g": r3(g), "temperature_c": round(t), "radius_km": round(w["radius_km"]), "mass_kg": w["mass_kg"], "density_kg_m3": round(w["density_kg_m3"]),
           "escape_velocity_km_s": r3(w["escape_velocity_km_s"]), "can_land": ground, "hazards": hazards, "moons": len(w.get("moons", []))}
    out.update(world_facts.facts(e["id"], w, planet, star, air, e.get("values", {}), r3))
    if "owner" in e.get("values", {}):
        out["owner"] = e["values"]["owner"]
    if "names" in e.get("values", {}):
        out["names"] = e["values"]["names"]
    held = []
    for m, x in materials.items():
        f = x["values"]["found"]
        if kind in f["worlds"]:
            if "denser_than" in f and w["density_kg_m3"] < f["denser_than"] or "colder_than_c" in f and t > f["colder_than_c"] or "hotter_than_c" in f and t < f["hotter_than_c"]:
                continue
            held.append(m)
    own = e.get("values", {}).get("materials", {})
    held = [m for m in own.get("also", []) + [x for x in held if x not in own.get("also", [])] if m not in own.get("without", [])]
    if held:
        out["materials"] = held
    return out


KINDS_OF_WORLD = dict(rock="Rock", desert="Desert", ice="Ice", lava="Volcanic", ocean="Ocean", living="Living", gas="Gas", icegiant="Ice")


def glance(e, v):
    """What a first look at a world tells, from the data, so that it is always true."""
    moon, k = "_moon_" in e["id"], v["world_kind"]
    what = f"{KINDS_OF_WORLD[k]} giant" if k in ("gas", "icegiant") else f"{KINDS_OF_WORLD[k]} {'moon' if moon else 'planet'}"
    g, t = v["gravity_g"], v["temperature_c"]
    s = f"{what}, {2 * v['radius_km']:,} km across. ".replace(",", " ", 0)
    s += f"{g:.2f} g, {t} °C ".replace("-", "\u2212") + ("at the cloud tops." if not v["can_land"] else "on average.")
    if "rings" in v:
        s += " It has rings."
    s += {"breathable": " You could breathe there.", "thin": " Thin air, not enough to breathe.", "none": ""}[v["air"]]
    return s + (" No ground to land on." if not v["can_land"] else "")


# ================================================================ building
def load_entries(of="entries", homes=(HOME, STORIES)):
    """Everything that people wrote, by id. homes=(HOME,) leaves out the stories."""
    entries = {}
    for a, ds, fs in (w for h in homes for w in os.walk(os.path.join(h, of))):
        ds.sort()
        for f in sorted(fs):
            rel = os.path.relpath(os.path.join(a, f), ROOT).replace(os.sep, "/")
            if not f.endswith(".json"):
                problem(rel, "isn't a .json file")
                continue
            try:
                e = read_json(os.path.join(a, f))
            except ValueError as err:
                problem(rel, f"isn't valid JSON: {err}")
                continue
            i, kind = e.get("id", ""), os.path.basename(a)
            if i != f[:-5]:
                problem(rel, f"the id is {i!r}, but must be the name of the file")
            if e.get("kind") != kind:
                problem(rel, f"the kind is {e.get('kind')!r}, but the folder says {kind}")
            if i in entries:
                problem(rel, f"the id {i} is used twice")
                continue
            entries[i] = e
    return entries


def related(e, entries, here):
    """The files that belong to a model, found by the naming rules of this repo."""
    m, out = e.get("model"), {}
    if not m:
        return dict(e.get("files", {}))
    d, name = os.path.split(m[:-4])
    top = m.split("/")[0]
    out["model"] = m
    lod = [p for k in (1, 2, 3) if (p := f"{d}/{name}_LOD{k}.glb") in here]
    if lod:
        out["lod"] = lod
    first = lambda *ps: next((p for p in ps if p in here or (not p.endswith(".glb") and os.path.exists(os.path.join(ROOT, p)))), None)
    ship = e["kind"] == "starship"
    wanted = {"hallways": (f"{d}/{name}_hallways.glb",), "sections": (f"{d}/damage/{name}_sections.glb",), "sections_data": (f"{d}/damage/{name}_sections.json",), "damaged": (f"{d}/damage/{name}_damaged.glb", f"{d}/{name}_damaged.glb"),
              "wreck": (f"{d}/damage/{name}_wreck.glb",), "shield": (f"{d}/effects/{name}_shield.glb", f"{d}/{name}_shield.glb") + ((f"{d}/effects/shield.glb",) if ship else ()),
              "movement": (f"{d}/{name}.movement.json",), "tones": (f"{d}/{name}.tones.json",)}
    if ship:
        wanted.update({k: (f"{d}/effects/{k}.glb",) for k in ("beam", "torpedo", "tractor_beam")})
    if ship or e["kind"] == "station":
        wanted["layout"] = (f"floor-plans/{top if ship else name}.json",)
    for k, ps in wanted.items():
        if (p := first(*ps)):
            out[k] = p
    out.update(e.get("files", {}))
    return out


PLAN_KIND = {"engine_room": "engine", "medical_bay": "medical"}                                                                # rooms that a floor plan calls something else


def rooms_of(e, entries):
    """Ids in the floor plan of its ship or station that this room's model fills."""
    place = entries.get(e["values"]["place"], {})
    plan = {"starship": e["model"].split("/")[0], "station": os.path.basename(place.get("model") or "")[:-4]}.get(place.get("kind"))
    path = f"floor-plans/{plan}.json"
    if not plan or not os.path.exists(os.path.join(ROOT, path)):
        return []
    what = lambda x: PLAN_KIND.get(x["values"]["room"], x["values"]["room"])
    here = [r["id"] for r in read_json(os.path.join(ROOT, path))["rooms"] if r["kind"] == what(e) and r.get("source") != "ship"]
    same = sorted((x["id"] for x in entries.values() if x["kind"] == "room" and x["values"]["place"] == e["values"]["place"] and what(x) == what(e)))
    return here[same.index(e["id"])::len(same)]

def picture(e, entries):
    if e.get("picture"):
        return e["picture"]
    top = (e.get("model") or "").split("/")[0]
    if not top and e["kind"] in ("system", "clothing"):
        src = entries.get(e.get("kit", ""), e)
        top = (src.get("model") or src.get("data") or "").split("/")[0]
    k = ROOM_PICTURES.get(e.get("values", {}).get("room")) if e["kind"] == "room" else PICTURES.get(e["kind"])
    p = f"{top}/renders/{k}.png" if top and k else None
    return p if p and os.path.exists(os.path.join(ROOT, p)) else None


def fill(text, entries, who, here=None):
    """{id} becomes the name of that entry, so that a name is written in one place only."""
    def name(m):
        x = entries.get(m.group(1))
        if not x:
            problem(who, f"its text points to {{{m.group(1)}}}, which doesn't exist")
            return m.group(0)
        return x.get("name", "?")
    return re.sub(r"\{([a-z0-9_]+)\}", name, text)


def everywhere(x, fn):
    return fn(x) if isinstance(x, str) else {k: everywhere(v, fn) for k, v in x.items()} if isinstance(x, dict) else [everywhere(v, fn) for v in x] if isinstance(x, list) else x


def system_bodies(data):
    return {(i + 1,): p for i, p in enumerate(data["planets"])} | {(i + 1, k + 1): m for i, p in enumerate(data["planets"]) for k, m in enumerate(p.get("moons", []))}


def build(entries, B, models, before):
    built, stars, starmap = {}, {}, {}
    try:
        starmap = read_json(os.path.join(ROOT, "star-map.json"))
    except (OSError, ValueError):
        notes.append("star-map.json can't be read, so places and relations are missing")
    places = {s["folder"]: s for s in starmap.get("systems", [])}
    folder = {e["culture"]: e["data"].split("/")[0] for e in entries.values() if e["kind"] == "system" and e.get("data")}
    who = {v: k for k, v in folder.items()}
    materials = {i: e for i, e in entries.items() if e["kind"] == "material" and "found" in e.get("values", {})}
    for i, e in entries.items():
        if e["kind"] == "system":
            try:
                stars[i] = read_json(os.path.join(ROOT, e["data"]))
            except (OSError, ValueError, KeyError):
                problem(i, f"{e.get('data')} can't be read")
    for i, e in entries.items():
        kind, b = e["kind"], {k: v for k, v in e.items() if k not in ("files", "data", "orbit", "picture", "notes", "tells")}
        v = dict(e.get("values", {}))
        world, files = None, {}
        if kind == "world":
            s, at = stars.get(e["system"]), tuple(e["orbit"])
            world = system_bodies(s).get(at) if s else None
            if not world:
                problem(i, f"{e['system']} has no body at {list(at)}")
                continue
            if world["name"] != e["name"]:
                problem(i, f"is called {e['name']}, but the system's own data says {world['name']} there. Change the one that is wrong")
            base = entries[e["system"]]["data"].rsplit("/", 1)[0]
            e = dict(e, model=f"{base}/{world['model']}")
            up = next((x for x in entries.values() if x["kind"] == "world" and x["system"] == e["system"] and x["orbit"] == list(at[:1])), {}).get("id") if len(at) == 2 else e["system"]
            v = world_values(e, world, materials, up, s["planets"][at[0] - 1], s["star"])
            sky = os.path.join(ROOT, base, world["model"][:-4] + "_ground.jpg")
            if os.path.exists(sky):
                files["ground"] = os.path.relpath(sky, ROOT).replace(os.sep, "/")
            if "glance" not in e.get("scan", {}):
                b["scan"] = {"glance": glance(e, v), **e.get("scan", {})}
            if e.get("lore"):
                b["lore"] = lore.finish(e["lore"], entries)
        files = {**related(e, entries, models.here), **files}
        if not models.here:                                            # a copy without models: what belonged together last time still does
            files = {**before.get(i, {}).get("files", {}), **files}
        got = models.get(files["model"], i) if e.get("model") and e.get("state") != "planned" else {}
        for k, p in files.items():
            for q in p if isinstance(p, list) else [p]:
                if k != "model" and not os.path.exists(os.path.join(ROOT, q)) and (models.here or not q.endswith((".glb", ".png", ".jpg"))):
                    problem(i, f"{q} doesn't exist")
        if (p := picture(e, entries)):
            if e.get("picture") and not os.path.exists(os.path.join(ROOT, p)) and models.here:
                problem(i, f"its picture {p} doesn't exist")
            files["picture"] = p
        if "split" in v:
            v = ship_values(e, got, files, B)
            rooms = [x["id"] for x in entries.values() if x["kind"] == "room" and x["values"].get("place") == i]
            if rooms:
                v["rooms"] = rooms
            if files.get("layout"):
                try:
                    v["layout_rooms"] = [r["id"] for r in read_json(os.path.join(ROOT, files["layout"]))["rooms"]]
                except (OSError, ValueError, KeyError):
                    notes.append(f"{i}: {files['layout']} can't be read yet")
        if kind == "room" and (here := rooms_of(e, entries)):
            v = {**v, "layout_rooms": here}
        if kind == "station" and got:
            docks = sorted({m[:-5] for m in got.get("markers", {}) if re.fullmatch(r"Dock_\d+_Rest", m)})
            v["docks"] = {d: "starship" if n < v.get("berths", 0) else "shuttlecraft" for n, d in enumerate(docks)}
        if kind == "system" and i in stars:
            s, at = stars[i], places.get(e["data"].split("/")[0], {})
            v.update(star={k: s["star"].get(k) for k in ("name", "class", "temperature_k", "mass_kg", "radius_km", "luminosity_sun", "lifetime_gyr")}, position_ly=at.get("xyz"), reach_ly=at.get("reach_ly"),
                     worlds=[x["id"] for x in entries.values() if x["kind"] == "world" and x["system"] == i])
            v["star"] = {k: r3(x) if isinstance(x, float) and k != "mass_kg" else x for k, x in v["star"].items()}
            names = {tuple(x["orbit"]) for x in entries.values() if x["kind"] == "world" and x["system"] == i}
            for at, w in system_bodies(s).items():
                if at not in names:
                    problem(i, f"{w['name']}, at {list(at)}, has no entry")
            files["model"] = f"{e['data'].rsplit('/', 1)[0]}/{s['star']['model']}"
            if s.get("companion"):
                v["second_star"] = {k: s["companion"].get(k) for k in ("name", "class")}
            b["name"] = e["name"]
            if s["system"] != e["name"]:
                problem(i, f"is called {e['name']}, but its data says {s['system']}")
        if kind == "anomaly":
            at = next((a for a in starmap.get("anomalies", []) if a["id"] == i), None)
            if not at:
                problem(i, "has no place under anomalies in star-map.json")
                continue
            near = sorted((math.dist(s["xyz"], at["xyz"]), who[f]) for f, s in places.items() if f in who)[:4]
            seen = lambda key, d, light: {key: round(4.83 - 2.5 * math.log10(light) + 5 * math.log10(d / 32.616), 1)} if light else {}
            v.update(position_ly=at["xyz"], reach_ly=at["reach_ly"], neighbors=[{"system": next(x["id"] for x in entries.values() if x["kind"] == "system" and x["culture"] == c), "distance_ly": r3(d),
                     **seen("magnitude", d, v["light_sun"]["usual"]), **seen("flare_magnitude", d, v["light_sun"].get("flare"))} for d, c in near])
        if kind == "capital":
            try:
                c = read_json(os.path.join(ROOT, os.path.dirname(e["model"]), "capital_data.json"))
                v.update(latitude=c.get("latitude_deg"), longitude=c.get("longitude_deg"), radius_km=r3(c.get("city_radius_m", 0) / 1000),
                         landmarks=[{"name": x["name"], "about": x.get("about", ""), "latitude": x["lat"], "longitude": x["lon"], "node": x["node"]} for x in c.get("landmarks", [])],
                         districts=[x["name"] for x in c.get("districts", [])])
                if c.get("name") != e["name"]:
                    problem(i, f"is called {e['name']}, but its data says {c.get('name')}")
            except (OSError, ValueError, KeyError):
                notes.append(f"{i}: its capital_data.json can't be read")
        if kind == "culture" and i in folder:
            links = {}
            for x in starmap.get("borders", []):
                pair = [who.get(f, f) for f in x["between"]]
                if "everyone" in pair:
                    a = next(p for p in pair if p != "everyone")
                    for o in [o for o in folder if o != a] if i == a else [a] if i != a else []:
                        links[o] = {"stance": x["kind"], "why": x["state"]}
                elif i in pair:
                    links[next(p for p in pair if p != i)] = {"stance": x["kind"], "why": x["state"]}
            v["relations"] = dict(sorted(links.items()))
        if kind in ("clothing", "people_kit") and e.get("kit", files.get("model")):
            kit = entries.get(e.get("kit", ""), e)
            try:
                k = read_json(os.path.join(ROOT, os.path.dirname(kit["model"]), "kit.json"))
                if kind == "people_kit":
                    v.update(faces=len(k["faces"]), hair=len(k["hair"]), outfits=sorted(k["outfits"]), gear=sorted(k["gear"]), skin_tones=len(k["skin_tones"]))
                else:
                    part = k[e["values"]["worn"]].get(e["values"]["part"])
                    if not part:
                        problem(i, f"{e['kit']} has no {e['values']['part']}")
                    else:
                        roles = part.get("roles")
                        v.update({x: y for x, y in (("node", part.get("node")), ("slot", part.get("slot")), ("roles", sorted(roles) if roles else None), ("dyes", sorted(part.get("dyes", {})) or None)) if y})
                        files["model"] = kit["model"]
            except (OSError, ValueError, KeyError) as err:
                notes.append(f"{i}: its kit can't be read yet ({type(err).__name__})")
        if files:
            b["files"] = dict(sorted(files.items(), key=lambda p: (p[0] != "model", p[0])))
        b.update({k: got[k] for k in MEASURED if got.get(k) and not (kind in ("world", "system") and k == "size_m")})
        b.pop("model", None)
        b["values"] = v
        if os.path.exists(os.path.join(HOME, "schema", "built", f"{kind}.json")):             # what the script worked out is checked too, not only what people wrote
            for t in conform(v, read_json(os.path.join(HOME, "schema", "built", f"{kind}.json")), f"built/{kind}.json"):
                problem(i, f"in catalog.json {t}")
        if kind == "world":
            for t in world_facts.doubts(v):
                problem(i, t)
        built[i] = b
    for i, b in built.items():                                         # names last, when all are known
        built[i] = {k: everywhere(x, lambda t, i=i: fill(t, entries, i)) if k not in ("files", "markers", "clips") else x for k, x in b.items()}
        if b["kind"] in ("dialogue", "scene", "character", "quest", "battle"):
            performance.ready(built[i])
    return built


# ================================================================ checks that a schema can't make
IDS = {"culture": "culture", "system": "system", "kit": "people_kit", "world": "world", "place": None, "around": None}
OPEN_ID = {"starship", "shuttlecraft", "station", "civilian_ship", "world", "ranged_weapon", "melee_weapon", "scanner", "tool", "derelict", "satellite", "beacon", "capital", "point_of_interest", "system"}


def texts(x, at=""):
    if isinstance(x, str):
        yield at, x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from texts(v, f"{at}.{k}" if at else k)
    elif isinstance(x, list):
        for n, v in enumerate(x):
            yield from texts(v, f"{at}[{n}]")


def check(entries, B, models):
    names = {}
    for i, e in entries.items():
        if e.get("kind") in OPEN_ID | {"spacesuit"} and isinstance(e.get("name"), str):
            names.setdefault(e["name"], i)
    people = " ".join(e.get("name", "") for e in entries.values() if e.get("kind") == "culture").split()
    words = sorted((n for n in names if len(n) > 3 and n not in people), key=len, reverse=True)
    find = re.compile(r"(?<![\w'])(" + "|".join(map(re.escape, words)) + r")(?![\w])") if words else None
    cultures = {i for i, e in entries.items() if e.get("kind") == "culture"}
    for i, e in entries.items():
        kind = e.get("kind")
        try:
            schema = schema_of(f"{kind}.json")
        except (OSError, ValueError):
            problem(i, f"there is no schema/{kind}.json that can be read")
            continue
        for t in conform(e, schema, f"{kind}.json"):
            problem(i, t)
        if kind in OPEN_ID - {"tool", "satellite", "beacon"}:                       # those are called what they are
            for w in re.findall(r"[a-z]{4,}", e.get("name", "").lower()):
                if w in i.split("_") and w not in ("moon", "planet"):
                    problem(i, f"its id holds {w!r} from its name. An id must survive a new name")
        for at, t in texts(e):
            last = at.split(".")[-1]
            if "TODO" in t or "???" in t:
                problem(i, f"{at} is still to be written")
            if re.search(r"[A-Za-z]:[\\/]|/Users/|[\w.]+@[\w.]+\.\w", t):
                problem(i, f"{at} holds a local path or an address, and everything here is public")
            if last in ("id", "name", "model", "data", "picture", "kind") or at.startswith("files"):
                continue
            if at.startswith(("short", "long", "scan", "secret", "look", "lore", "hail", "values.found", "values.way")) and " " in t:
                if t[-1] not in ".?!\u201d\"" and not at.startswith("look"):
                    problem(i, f"{at} doesn't end like a sentence")
                for m in find.finditer(t) if find else []:
                    before = t[:m.start()].rstrip()
                    if (" " in m.group(1) and m.group(1)[0].isupper()) or (before and before[-1] not in ".?!:\u201c\""):
                        problem(i, f"{at} writes the name {m.group(1)}. Write {{{names[m.group(1)]}}} instead, so that a new name reaches it")
        for k, want in IDS.items():
            for x in [e.get(k)] + [e.get("values", {}).get(k)]:
                if x and not (k == "culture" and x == "none"):
                    if x not in entries or want and entries[x]["kind"] != want:
                        problem(i, f"{k} is {x!r}, and there is no such {want or 'entry'}")
        v = e.get("values", {})
        if "split" in v and sum(v["split"].values()) != 100:
            problem(i, f"its power split adds up to {sum(v['split'].values())}, not 100")
        for k, x in (("beams", "beam"), ("torpedoes", "torpedo")):
            if "split" in v and bool(v["split"].get(k)) != (x in v):
                problem(i, f"give it both {k} in its split and a {x}, or neither")
        if "crew" in v and not v["crew"]["fewest"] <= v["crew"]["normal"] <= v["crew"]["most"]:
            problem(i, "its crew must grow from fewest to normal to most")
        if kind in ("ranged_weapon", "melee_weapon") and "damage" in v:
            h = B["hand"]
            have, want = budget(kind, v), h["ranged_budget" if kind == "ranged_weapon" else "melee_budget"]
            if abs(have / want - 1) > h["budget_tolerance"]:
                problem(i, f"its strength budget is {have:.0f}, more than {h['budget_tolerance']:.0%} away from {want} (balance.md)")
        if kind in ("good", "material"):
            for k in ("made_by", "wanted_by", "banned_by"):
                for c in v.get(k, []):
                    if c not in cultures:
                        problem(i, f"{k} names {c!r}, which is no culture")
            if set(v.get("made_by", [])) & set(v.get("wanted_by", [])):
                problem(i, "the same culture makes it and wants it")
        if kind == "asteroid":
            for m in v.get("materials", {}):
                if entries.get(m, {}).get("kind") != "material":
                    problem(i, f"materials names {m!r}, which is no material")
    for i, t in lore.check(entries):
        problem(i, t)
    used = {e.get("model") for e in entries.values()}
    for i, e in entries.items():
        used |= {p for x in e.get("files", {}).values() for p in ([x] if isinstance(x, str) else x)}
    for p in sorted(models.here - used):
        if not NOT_ALONE.search("/" + p) and "/home-system/bodies/" not in p:
            notes.append(f"{p} has no entry yet")


def check_examples(examples, entries, built):
    """catalog/examples and stories/old-form/examples show how something is written. They are checked like everything else, and are never in catalog.json."""
    for i, e in examples.items():
        if i in entries:
            problem(i, "is an example and an entry. Delete the example, or give it another id")
        for t in conform(e, schema_of(f"{e['kind']}.json"), f"{e['kind']}.json"):
            problem(i, t)
    story_check.check({**entries, **examples}, built, problem, notes.append, set(examples))


def check_ids(entries, past, old):
    """An id lives as long as there are saved games: it may end only in the list of retired ids, and never comes back. True if catalog.json may be written."""
    good, gone = True, {}
    for r in past["retired"]:
        i, new, at = r.get("id"), r.get("replaced_by"), r.get("version")
        if i in gone:
            problem(i, "is retired twice in versions.json")
        gone[i] = new
        if i in entries:
            problem(i, "is retired, and an id is never used again. Give the new entry another one")
            good = False
        if new is not None and new not in entries:
            problem(i, f"is retired in favor of {new!r}, which doesn't exist. Name an entry that does, or null")
        if not isinstance(at, int) or not 1 < at <= past["version"]:
            problem(i, f"is retired in version {at!r}, but versions.json is at {past['version']}. Raise its version when you retire an id")
    for i in sorted({*old.get("entries", {}), *(r["id"] for r in old.get("retired", []))} - set(entries) - set(gone)):
        problem(i, "has vanished. Bring its entry back, or add it to retired in catalog/versions.json with its replacement or null")
        good = False
    if past["version"] < old.get("version", 1):
        problem("versions.json", f"is at {past['version']}, but catalog.json is at {old['version']} already")
        good = False
    return good


def budget(kind, v):
    """What a hand weapon is worth: harm or stun a second, more for reach and for stopping blows, and less for a cell that runs out soon."""
    harm = max(v["damage"], v.get("stun", 0) * .8) / v["interval_s"]
    if kind == "melee_weapon":
        return harm * v["reach_m"] ** .5 / (1 - v["blocks"] / 2)
    time_to_empty = v["shots"] * v["interval_s"]
    return harm * (v["range_m"] / 60) ** .35 * (time_to_empty / (time_to_empty + v["reload_s"]))


def main(args):
    sys.stdout.reconfigure(encoding="utf-8")
    start = time.time()
    if args[:1] == ["--new"]:
        kind, i = args[1:3]
        if not os.path.exists(os.path.join(HOME, "schema", f"{kind}.json")):
            sys.exit(f"The catalog has no kind {kind}. Stories are written as scripts: see stories/the-fire-on-verity.md")
        s = schema_of(f"{kind}.json")
        path = os.path.join(HOME, "entries", kind, i + ".json")
        if os.path.exists(path) or i in load_entries():
            sys.exit(f"{i} exists already")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        write_json(path, json.dumps({**blank(s, f"{kind}.json"), "id": i, "kind": kind}, indent=1, ensure_ascii=False) + "\n")
        sys.exit(f"Started {os.path.relpath(path, ROOT)}. Replace every TODO, then run python tools/catalog.py")
    try:
        old = read_json(OUT)
        before = old["entries"]
    except (OSError, ValueError, KeyError):
        old, before = {}, {}
    if args[:1] == ["--show"]:
        found = before.get(args[1]) or {**load_entries("examples"), **load_entries(homes=(STORIES,))}.get(args[1])
        if found and args[1] not in before:                             # an example or a story, with its names filled in
            found = performance.ready({k: everywhere(x, lambda t: fill(t, before, args[1])) for k, x in found.items() if k != "notes"})
        print(json.dumps(found or "no such id in catalog.json", indent=1, ensure_ascii=False))
        return
    B = read_json(os.path.join(HOME, "balance.json"))
    examples = load_entries("examples")
    last = {b["files"]["model"]: {k: b[k] for k in MEASURED if k in b} for b in before.values() if b.get("files", {}).get("model")}
    entries, models = load_entries(), Models(last)
    if not models.here:
        notes.append("No models here, as in a fresh copy of the repo: their last measurements stay, and paths to them aren't checked")
    check(entries, B, models)
    past = read_json(VERSIONS)
    keep = check_ids(entries, past, old)
    broken = {p.split(":")[0] for p in problems}
    try:
        built = build(entries, B, models, before)
    except Exception as err:                                            # noqa: BLE001  a broken entry explains itself above
        if not problems:
            raise
        built = None
        problem("build", f"stopped ({type(err).__name__}: {err}). Fix what is listed above first")
    if built is not None:
        story_check.check(entries, built, problem, notes.append)
        check_examples(examples, entries, built)
        found, told, ideas = lore_told.check(entries, built, problem, notes.append)
        story_check.remembered(built)                                   # marks the answers that a later story asks about
        for i, e in built.items():
            for n, x in [*e["values"].get("nodes", {}).items(), ("uses", {"answers": e["values"].get("uses", [])})] if e["kind"] in ("dialogue", "thing") else ():
                for k, answer in enumerate(x.get("answers", []), 1):
                    if answer["noted"] and "note" not in answer:
                        (notes.append if e.get("draft") else lambda w, i=i: problem(i, w))(f"{i}: answer {k} of {n} is asked about later, so it needs a note for the player's own notes")
                    if not answer["noted"] and "note" in answer:
                        problem(i, f"answer {k} of {n} has a note, and nothing ever asks about it: that promises something that won't come")
        performance.translations(story_check.lines(built), problem, notes.append)
    played = performance.table(problem, notes.append, old.get("performance", {}))
    things = load_entries(homes=(HOME,))
    counts = {}
    for e in things.values():
        counts[e.get("kind")] = counts.get(e.get("kind"), 0) + 1
    for n in notes:
        print("NOTE   ", n)
    for p in problems:
        print("PROBLEM", p)
    wrote = ""
    if "--check" not in args and built is not None and not keep:
        wrote = "catalog.json was NOT written. "
    elif "--check" not in args and built is not None:
        models.save()
        head = {"about": "Built by tools/catalog.py from catalog/entries. Don't edit it. Meters, seconds, kilograms, degrees Celsius; positions in the model's glTF axes (Y up).", "version": past["version"],
                "counts": dict(sorted(counts.items())), "retired": past["retired"], "marker_directions": MARKERS, "performance": played}
        text = json.dumps(head, ensure_ascii=False)[:-1] + ', "entries": {\n' + ",\n".join(f"{json.dumps(i)}: {json.dumps(built[i], ensure_ascii=False, separators=(',', ':'))}" for i in sorted(things)) + "\n}}\n"
        write_json(os.path.join(STORIES, "text", "en.json"), json.dumps({"about": "Every line of the story. Built by tools/catalog.py, so don't edit. A translation is a copy with the same ids: text/de.json", "lines": story_check.lines(built)}, indent=1, ensure_ascii=False) + "\n")
        write_json(lore_told.LIST, lore_told.page(entries, found, told, ideas))
        wrote = "catalog.json written. " if write_json(OUT, text) else "catalog.json was up to date. "
    if built is not None:
        print(lore_told.summary(found, told))
    print(f"{len(things)} entries of {len(counts)} kinds and {len(entries) - len(things)} of stories in the old form, {models.read} models measured, {len(problems)} problems, {len(notes)} notes. {wrote}{time.time() - start:.1f} s")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
