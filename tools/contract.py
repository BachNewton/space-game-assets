"""Puts everything an agent needs to build the game into catalog/catalog.json, so that it is the only file that anybody hands over.

tools/catalog.py calls parts() when it writes the file. The texts and formats stay in their own files, where people and agents change them;
here they are only copied, so never edit them in catalog.json.
"""
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUIDES = ["building-a-game.md", "catalog/README.md", "interior-standard.md", "docking-standard.md", "people-kits.md", "universe-guide.md", "story-guide.md", "ui/style.md",
          "trade/README.md", "mining/README.md", "effects/README.md", "shared/README.md", "shared/ground/README.md", "shared/sky/README.md", "shared/sky/anomalies/README.md",
          "changes.md", "LICENSE.md"]
DATA = ["animations.json", "star-map.json", "ui/tokens.json", "ui/instruments/instruments.json", "ui/screens/*.json", "floor-plans/*.json"]
ONLY = {"universe-guide.md": ["3. Weapons", "10. Movement", "11. Damage", "24. Landing", "28. Who arrives"],                # the rest of these two is for those who make the assets and write
        "story-guide.md": ["Trade and mining", "What changes because", "Who the player is", "A friend comes", "An open world", "Seven kinds of stories", "The world never freezes", "Battles",
                           "Heard, not read", "When something was noted"]}
LEAVES_OUT = re.compile(r"[A-Za-z]:[\\/]Users|scratchpad", re.I)          # nothing of anybody's own computer goes out
START = [
    "You are an AI agent that builds a game from this file. It is the only file you were given, and it holds all data, rules and instructions.",
    "It is several megabytes. Load it with a script and query it. Don't read it from top to bottom.",
    "1. Read guides['building-a-game.md'] completely. Each guide is a list of lines; join them with a newline.",
    "2. Read guides['catalog/README.md']: it explains every field of an entry.",
    "3. entries[id] is one thing in the game: a ship, a room, a person, a quest, a conversation. entries[id].kind says what it is; counts lists the kinds.",
    "4. formats[kind] is the JSON Schema of what authors write for that kind, with the meaning and limits of each field. '$ref': 'common.json#/...' points into formats.common. formats_built[kind], where it exists, is the schema of `values` as they are here. "
    "Entries here hold more than formats says: what was measured in the models and worked out.",
    "5. Where a guide or an entry names a file, look for that path in guides, then in data. Anything else is a model, texture, sound of the interface, shader or script: models come from the release, the others from the repository.",
    "6. guides['building-a-game.md'], 'Get everything', says how to download the release. Use the release that belongs to this file: names can change between releases.",
    "7. Write code for a kind, never for one id. Store only ids. Skip what an entry doesn't have, and log it.",
    "8. To prove that your reader works, play entries of the kinds quest, dialogue, scene, thing and fact as text first. tools/play.py in the repository does exactly that.",
]


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        text = f.read()
    if LEAVES_OUT.search(text):
        raise SystemExit(f"{name} names a folder of somebody's own computer, so it can't go into catalog.json")
    return text


def guide(name):
    """Its lines; of a guide in ONLY just the named sections."""
    lines = read(name).rstrip("\n").split("\n")
    if name not in ONLY:
        return lines
    heads = [n for n, x in enumerate(lines) if x.startswith("## ")] + [len(lines)]
    out = [lines[0], "Only the sections that a game needs."]
    for want in ONLY[name]:
        here = [(a, b) for a, b in zip(heads, heads[1:]) if lines[a][3:].startswith(want)]
        if len(here) != 1:
            raise SystemExit(f"{name} has no section '{want}' any more. Correct ONLY in tools/one_file.py")
        out += [""] + lines[slice(*here[0])]
    return out


def parts():
    """start, guides, formats, formats_built and data, as catalog.json holds them."""
    named = lambda folder: {os.path.basename(p)[:-5]: json.loads(read(os.path.relpath(p, ROOT))) for p in sorted(glob.glob(os.path.join(ROOT, folder, "*.json")))}
    files = [os.path.relpath(p, ROOT).replace(os.sep, "/") for d in DATA for p in sorted(glob.glob(os.path.join(ROOT, d)))]
    last = re.search(r"^# Changes since release (v\d+)", read("changes.md"), re.M).group(1)
    newer = (f"9. guides['changes.md'] lists what is newer here than release {last}. As long as no release after {last} exists, its models lack those things or use older names: "
             "build the data side first (load, validate, play the stories as text), and wire ships, rooms and people when the next release is out.")
    return {"start": START + [newer], "guides": {g: guide(g) for g in GUIDES}, "formats": named("catalog/schema"), "formats_built": named("catalog/schema/built"),
            "data": {f: json.loads(read(f)) for f in files}}


def write(head, entries):
    """The file as text. The first lines are short, because an agent that opens a file sees only its beginning, and cuts long lines."""
    short = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    rows = lambda d: "{\n" + ",\n".join(f"{json.dumps(k, ensure_ascii=False)}: {short(d[k])}" for k in d) + "\n}"
    p = parts()
    out = ['"start": [\n' + ",\n".join(json.dumps(s, ensure_ascii=False) for s in p["start"]) + "\n]"]
    out += [f"{json.dumps(k)}: {short(v)}" for k, v in head.items()]
    out += ['"guides": {\n' + ",\n".join(f"{json.dumps(k)}: [\n" + ",\n".join(json.dumps(s, ensure_ascii=False) for s in v) + "\n]" for k, v in p["guides"].items()) + "\n}"]
    out += [f'"{k}": {rows(p[k])}' for k in ("formats", "formats_built", "data")]
    return "{\n" + ",\n".join(out) + ',\n"entries": ' + rows({i: entries[i] for i in sorted(entries)}) + "\n}\n"
