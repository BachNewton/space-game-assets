"""Builds contract.json: the one file for whoever builds the game's engine. It says what every piece of content looks like and what an engine does with it, and holds no content but one example of each kind.

    python tools/contract.py            compares it with today's content and guides, and writes nothing
    python tools/contract.py --change   writes it. An engine that exists may have to follow, so the version rises when a format changes, and changes.md needs a line

tools/catalog.py checks every entry of catalog/catalog.json against it: content that breaks the contract is a PROBLEM there.
The formats come from catalog/schema (what people write, with the meaning of each field), widened by what the catalog adds: measured sizes, markers, clips, values worked out.
"""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "contract.json")
GUIDES = ["building-a-game.md", "catalog/README.md", "interior-standard.md", "docking-standard.md", "people-kits.md", "universe-guide.md", "story-guide.md", "ui/style.md",
          "trade/README.md", "mining/README.md", "effects/README.md", "shared/README.md", "shared/ground/README.md", "shared/sky/README.md", "shared/sky/anomalies/README.md"]
ONLY = {"universe-guide.md": ["3. Weapons", "10. Movement", "11. Damage", "24. Landing", "28. Who arrives"],                # the rest of these two is for those who make the assets and write
        "story-guide.md": ["Trade and mining", "What changes because", "Who the player is", "A friend comes", "An open world", "Seven kinds of stories", "The world never freezes", "Battles",
                           "Heard, not read", "When something was noted"]}
FILES = ["floor-plans/*.json", "*/damage/*_sections.json", "ui/screens/*.json", "star-map.json", "animations.json"]                                        # other files with content that an engine reads
FIXED = ["ui/instruments/instruments.json", "ui/tokens.json"]                                                                  # not content: every ship's glass shows these, so engines build them in
LEAVES_OUT = re.compile(r"[A-Za-z]:[\\/]Users|scratchpad", re.I)                                                               # nothing of anybody's own computer goes out
NAMED = re.compile(r"_\d+(_|$)|[A-Z./]")                                                                                       # keys that are names of things, not fields
XYZ = {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3}
MEASURED = {                                                                                                                   # what the catalog measures in every model, by field
    "size_m": {"type": "object", "properties": {"width": {"type": "number"}, "height": {"type": "number"}, "length": {"type": "number"}}, "required": ["width", "height", "length"],
               "description": "The model's box in its rest pose: along X, Y and Z"},
    "center_m": {**XYZ, "description": "The middle of that box, from the model's origin"},
    "collision_m3": {"type": "number", "description": "Volume of all Collision_ shapes together"},
    "triangles": {"type": "integer", "description": "Of the full model"},
    "markers": {"type": "object", "additionalProperties": {"type": "object", "properties": {"position": XYZ, "rotation": {**XYZ, "minItems": 4, "maxItems": 4}}, "required": ["position", "rotation"]},
                "description": "Named points, by the name of their node. position in meters from the model's origin, rotation as a quaternion x, y, z, w, both in the model's space with parents and scale worked in. "
                               "They hold for the rest pose: while a clip runs, read the node. marker_directions says which way each kind points"},
    "clips": {"type": "object", "additionalProperties": {"type": "object", "properties": {"seconds": {"type": "number"}, "loop": {"type": "boolean"}}, "required": ["seconds", "loop"]},
              "description": "Animations in the model, by name. models_need says which ones every model of a kind has"},
}
START = [
    "You are an AI agent that builds the engine of a space game. This file is the contract between you and the content: what every piece of content looks like, and what the engine does with it.",
    "It is the only file you were given. The content itself is made by others, grows all the time and always follows this contract. Build against the contract, never against one piece of content.",
    "1. Read guides['building-a-game.md'] completely, then guides['catalog/README.md'], which explains every field. Each guide is a list of lines; join them with a newline. Read the other guides when you work on their subject.",
    "2. Content comes as catalog/catalog.json: {'version', 'entries': {id: entry}, ...}. entry.kind names its format: schema['$defs'][kind]. schema is one JSON Schema (draft 2020-12) for the whole file catalog.json.",
    "3. file_formats holds the schemas of the other content files, by path ('*' stands for any name). models_need says which animations every model of a kind has. marker_directions says which way each named point of a model faces.",
    "4. fixed holds data that is part of the engine's own look and work, not content: read it into your build.",
    "5. examples[kind] is one real entry of each kind, so that you can test before any content arrives. They may name ids that aren't here: skip and log those.",
    "6. On loading content, validate it against schema. Skip what fails and log its id and field; never crash on it. A field that isn't required may be missing: that thing then doesn't have it. Ignore fields and kinds that you don't know: a later version may add them.",
    "7. Write code for a kind, never for one id. Store only ids in saved games. Take paths from files, never build them.",
    "8. 'contract' is the number of this contract. It rises when a format changes. Report what you had to guess, what contradicts itself and what is missing: id or kind, field, and what you expected.",
]


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        text = f.read()
    if LEAVES_OUT.search(text):
        raise SystemExit(f"{name} names a folder of somebody's own computer, so it can't go into contract.json")
    return text


def guide(name):
    """Its lines; of a guide in ONLY just the named sections."""
    lines = read(name).rstrip("\n").split("\n")
    if name not in ONLY:
        return lines
    heads = [n for n, x in enumerate(lines) if x.startswith("## ")] + [len(lines)]
    out = [lines[0], "Only the sections that an engine needs."]
    for want in ONLY[name]:
        here = [(a, b) for a, b in zip(heads, heads[1:]) if lines[a][3:].startswith(want)]
        if len(here) != 1:
            raise SystemExit(f"{name} has no section '{want}' any more. Correct ONLY in tools/contract.py")
        out += [""] + lines[slice(*here[0])]
    return out


def learn(vals):
    """The schema that fits all these values."""
    kinds = {"null" if v is None else "boolean" if isinstance(v, bool) else "number" if isinstance(v, (int, float)) else "string" if isinstance(v, str) else "array" if isinstance(v, list) else "object" for v in vals}
    s = {"type": sorted(kinds)[0] if len(kinds) == 1 else sorted(kinds)}
    lists, dicts = [v for v in vals if isinstance(v, list)], [v for v in vals if isinstance(v, dict)]
    if any(lists):
        s["items"] = learn([x for v in lists for x in v])
        size = {len(v) for v in lists}
        if len(size) == 1 and len(lists) > 5 and size & {2, 3, 4}:
            s.update(minItems=len(lists[0]), maxItems=len(lists[0]))
    if dicts:
        keys = {k: [d[k] for d in dicts if k in d] for k in dict.fromkeys(k for d in dicts for k in d)}
        rare = sum(len(v) for v in keys.values()) < .4 * len(keys) * len(dicts)
        if keys and (sum(bool(NAMED.search(k)) for k in keys) > len(keys) / 2 or len(keys) > 15 and rare):
            s["additionalProperties"] = learn([x for v in keys.values() for x in v])
        else:
            s["properties"] = {k: learn(v) for k, v in keys.items()}
            s["required"] = [k for k, v in keys.items() if len(v) == len(dicts)]
    return s


def rename(x, home):
    """Formats in one document: '$ref' points into its own $defs."""
    if isinstance(x, list):
        return [rename(v, home) for v in x]
    if not isinstance(x, dict):
        return x
    out = {k: rename(v, home) for k, v in x.items()}
    if "$ref" in x:
        name, _, path = x["$ref"].partition("#")
        out["$ref"] = f"#/$defs/{(name or home)[:-5]}.{path.split('/')[-1]}"
    return out


def widen(s, vals, defs, fits):
    """s, changed only where these values don't fit it: fields it doesn't know are learned, and nothing stays required that isn't always there."""
    if fits(s, vals):
        return s
    if "$ref" in s:
        s = {**defs[s["$ref"].split("/")[-1]], **{k: v for k, v in s.items() if k != "$ref"}}
    s = dict(s)
    dicts, lists = [v for v in vals if isinstance(v, dict)], [v for v in vals if isinstance(v, list)]
    if s.get("type") == "object" and len(dicts) == len(vals):
        props, more = dict(s.get("properties", {})), s.get("additionalProperties", True)
        for k in dict.fromkeys(k for d in dicts for k in d):
            have = [d[k] for d in dicts if k in d]
            if k in props:
                props[k] = widen(props[k], have, defs, fits)
            elif not isinstance(more, dict):
                props[k] = learn(have)
        if isinstance(more, dict):
            s["additionalProperties"] = widen(more, [v for d in dicts for k, v in d.items() if k not in props], defs, fits)
        s["properties"], s["required"] = props, [k for k in s.get("required", []) if all(k in d for d in dicts)]
        return s
    if s.get("type") == "array" and len(lists) == len(vals):
        return {**s, "items": widen(s.get("items", {}), [x for v in lists for x in v], defs, fits)}
    got = learn(vals)
    return {**got, "description": s["description"]} if "description" in s else got


def opened(s):
    """Readers ignore fields that they don't know, so the contract never forbids one."""
    if isinstance(s, list):
        return [opened(v) for v in s]
    return {k: opened(v) for k, v in s.items() if not (k == "additionalProperties" and v is False) and not (k in ("required", "properties") and not v) and k != "$schema"} if isinstance(s, dict) else s


def checker(schema):
    """conform() of tools/catalog.py, for a schema in one document."""
    import catalog
    catalog.resolve.__defaults__[0]["contract.json"] = schema
    return lambda s, v, at="": catalog.conform(v, s, "contract.json", at)


def example(entries):
    """A real entry that shows as many fields as it can and stays small."""
    fields = lambda x, at="": {at} | {p for k, v in x.items() for p in fields(v, at + "." + re.sub(r"\d+", "", k))} if isinstance(x, dict) else {at} | {p for v in x for p in fields(v, at + "[]")} if isinstance(x, list) else {at}
    size = lambda e: len(json.dumps(e))
    small = [e for e in entries if size(e) < 9000] or sorted(entries, key=size)[:1]
    return max(small, key=lambda e: (e.get("state") == "ready", len(fields(e)), e["id"]))


def build(content):
    """The contract for this catalog, without its number."""
    written = {os.path.basename(p)[:-5]: json.loads(read(os.path.relpath(p, ROOT))) for p in sorted(glob.glob(os.path.join(ROOT, "catalog", "schema", "*.json")))}
    ready = {os.path.basename(p)[:-5]: json.loads(read(os.path.relpath(p, ROOT))) for p in sorted(glob.glob(os.path.join(ROOT, "catalog", "schema", "built", "*.json")))}
    defs = {f"{n}.{k}": rename(d, n + ".json") for n, s in written.items() for k, d in s.get("$defs", {}).items()}
    defs |= {f"{n}_values.{k}": rename(d, n + "_values.json") for n, s in ready.items() for k, d in s.get("$defs", {}).items()}
    defs |= {f"measured.{k}": v for k, v in MEASURED.items()}
    check = checker({"$defs": defs})
    fits = lambda s, vals: not any(check(s, v) for v in vals)
    kinds = {}
    for e in content["entries"].values():
        kinds.setdefault(e["kind"], []).append(e)
    for kind, es in sorted(kinds.items()):
        s = rename(written[kind], kind + ".json")
        s.pop("$defs", None)
        if kind in ready:
            s["properties"]["values"] = {k: v for k, v in rename(ready[kind], kind + "_values.json").items() if k != "$defs"}
        s["properties"] |= {k: {"$ref": f"#/$defs/measured.{k}"} for k in MEASURED if any(k in e for e in es)}
        defs[kind] = widen(s, es, defs, fits)
    rest = {k: learn([v]) for k, v in content.items() if k not in ("entries", "about", "counts")} | {"counts": {"type": "object", "additionalProperties": {"type": "integer"}, "description": "Entries of each kind. A kind may be missing"}}
    whole = {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object", "required": ["version", "entries"],
             "properties": {**rest, "entries": {"type": "object", "additionalProperties": {"type": "object", "required": ["id", "kind"],
                 "allOf": [{"if": {"properties": {"kind": {"const": k}}, "required": ["kind"]}, "then": {"$ref": f"#/$defs/{k}"}} for k in sorted(kinds)]}}}, "$defs": opened(defs)}
    formats = {}
    for p in FILES:
        found = sorted(glob.glob(os.path.join(ROOT, p)))
        if found:
            formats[p] = learn([json.loads(read(os.path.relpath(f, ROOT))) for f in found])
    clips = json.loads(read("animations.json"))["every_asset_of_a_kind_has"]
    return {"start": START, "units": "Meters, seconds, kilograms, degrees Celsius. Positions in the axes of glTF: Y up, a model's front +Z, its left +X.", "models_need": clips, "marker_directions": content["marker_directions"],
            "performance": content["performance"], "guides": {g: guide(g) for g in GUIDES}, "schema": whole, "file_formats": formats, "fixed": {f: json.loads(read(f)) for f in FIXED},
            "examples": {k: example(es) for k, es in sorted(kinds.items())}}


def text(c):
    """The first lines are short, because an agent that opens a file sees only its beginning, and cuts long lines."""
    short = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    rows = lambda d: "{\n" + ",\n".join(f"{json.dumps(k, ensure_ascii=False)}: {short(v)}" for k, v in d.items()) + "\n}"
    lines = lambda x: "[\n" + ",\n".join(json.dumps(s, ensure_ascii=False) for s in x) + "\n]"
    out = []
    for k, v in c.items():
        if k == "guides":
            v = "{\n" + ",\n".join(f"{json.dumps(g)}: {lines(x)}" for g, x in v.items()) + "\n}"
        elif k == "schema":
            v = "{\n" + ",\n".join(f"{json.dumps(a)}: {rows(x) if a == '$defs' else short(x)}" for a, x in v.items()) + "\n}"
        else:
            v = lines(v) if k == "start" else rows(v) if k in ("file_formats", "fixed", "examples", "models_need") else short(v)
        out.append(f"{json.dumps(k)}: {v}")
    return "{\n" + ",\n".join(out) + "\n}\n"


def broken(entries):
    """What in these entries doesn't keep the contract as it is written in contract.json: [(id, what)]."""
    if not os.path.exists(OUT):
        return []
    s = json.loads(read("contract.json"))["schema"]
    check = checker(s)
    return [(i, f"breaks the contract: {t}. If that is intended: python tools/contract.py --change") for i, e in entries.items()
            for t in (check(s["$defs"][e["kind"]], e) if e["kind"] in s["$defs"] else [f"{e['kind']} is a new kind"])]


def main(args):
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    content = json.loads(read("catalog/catalog.json"))
    new = build(content)
    old = json.loads(read("contract.json")) if os.path.exists(OUT) else None
    wire = lambda c: {k: c.get(k) for k in ("models_need", "marker_directions", "performance", "schema", "file_formats", "fixed")}
    moved = old is not None and wire(old) != json.loads(json.dumps(wire(new)))
    new = {"start": new.pop("start"), "contract": 1 if old is None else old["contract"] + moved, **new}
    check = checker(new["schema"])
    bad = [(i, t) for i, e in content["entries"].items() for t in check(new["schema"]["$defs"][e["kind"]], e)]
    for i, t in bad[:20]:
        print("PROBLEM", i, t)
    same = old == json.loads(json.dumps(new))
    print("contract.json is up to date" if same else f"contract.json {'is missing' if old is None else 'differs: ' + ('a format changed' if moved else 'only texts or examples')}")
    if "--change" in args and not bad and not same:
        with open(OUT, "w", encoding="utf-8", newline="\n") as f:
            f.write(text(new))
        print(f"Written: contract {new['contract']}, {os.path.getsize(OUT):,} bytes, {len(new['examples'])} kinds")
        same = True
    sys.exit(0 if same and not bad else 1)


if __name__ == "__main__":
    main(sys.argv[1:])
