"""Keeps the engineering interface: whatever an engineer has wired up to a model must still work with its next version.

    python tools/interface.py [file or folder ...]      check models against interface.json (all of them by default)
    python tools/interface.py --add                     record new models, markers and clips, once they are published
    python tools/interface.py --approved "<words>" <file> ...    record a break that Kyle has approved, for these files only

interface.json lists, for every published model: its path, its markers (every empty node), its bones, its clips, its face shapes, and the
named parts a game switches or senses. They may move, and new ones may come. None may disappear or be renamed. What a name means
has to stay the same too, such as which way a marker points; that can't be measured here, so it is up to whoever makes the change.
Lighter versions (_LOD1 and so on) aren't listed: everything to wire up is in the full model.
"""
import json
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOK = os.path.join(ROOT, "interface.json")
PARTS = re.compile(r"^(Trigger_|BayField_|AirlockPlug_|Helper_|Shield|Airlock_.*_Light_(Safe|Unsafe)|Map_|Screen_)|_Screen$")
WORDS = dict(markers="marker", bones="bone", clips="clip", shapes="face shape", parts="part")


def read(path):
    with open(path, "rb") as f:
        f.read(12)
        j = json.loads(f.read(struct.unpack("<II", f.read(8))[0]))
    bones = {i for s in j.get("skins", []) for i in s["joints"]}
    nodes = [(i, n.get("name", ""), "mesh" in n) for i, n in enumerate(j.get("nodes", []))]
    has = dict(markers={n for i, n, mesh in nodes if not mesh and i not in bones}, bones={n for i, n, _ in nodes if i in bones},
               clips={a.get("name", "") for a in j.get("animations", [])}, parts={n for _, n, mesh in nodes if mesh and PARTS.search(n)},
               shapes={t for m in j.get("meshes", []) for t in m.get("extras", {}).get("targetNames", [])},
               solid={"Collision_"} if any(n.startswith("Collision_") for _, n, _ in nodes) else set())
    return {k: sorted(v - {""}) for k, v in has.items() if v - {""}}


def load_book():
    book = json.load(open(BOOK, encoding="utf-8"))
    return {f: {k: book["lists"][i] for k, i in m.items()} for f, m in book["models"].items() if not re.search(r"_LOD\d\.glb$", f)}, book.get("approved_breaks", [])


def save(models, breaks):
    """The same list of names is written once, however many models share it."""
    lists, seen, out = [], {}, {}
    for f in sorted(models):
        out[f] = {}
        for k, v in models[f].items():
            key = tuple(v)
            if key not in seen:
                seen[key] = len(lists)
                lists.append(v)
            out[f][k] = seen[key]
    with open(BOOK, "w", encoding="utf-8", newline="\n") as f:
        f.write('{"approved_breaks": ' + json.dumps(breaks, ensure_ascii=False) + ',\n"models": {\n' + ",\n".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in out.items())
                + '\n},\n"lists": [\n' + ",\n".join(json.dumps(v, ensure_ascii=False) for v in lists) + "\n]}\n")


def broken(f, old):
    path = os.path.join(ROOT, f)
    if not os.path.exists(path):
        return ["the whole file is gone or renamed"]
    now = read(path)
    lost = {k: sorted(set(v) - set(now.get(k, []))) for k, v in old.items()}
    return [f"{WORDS[k]} {n} is gone" if k != "solid" else "it has no Collision_ parts any more" for k, v in lost.items() for n in v]


def published():
    listed = os.path.join(ROOT, "downloads", "models", "models.json")
    return [m["file"] for m in json.load(open(listed, encoding="utf-8"))]


if __name__ == "__main__":
    args = sys.argv[1:]
    models, breaks = load_book() if os.path.exists(BOOK) else ({}, [])
    if "--approved" in args:
        words, files = args[args.index("--approved") + 1], [os.path.relpath(os.path.abspath(a), ROOT).replace("\\", "/") for a in args[args.index("--approved") + 2:]]
        if not files or any(f not in models for f in files):
            sys.exit("name the files the approval is for, as interface.json lists them")
        for f in files:
            breaks.append(dict(file=f, approved=words, lost=broken(f, models[f])))
            if os.path.exists(os.path.join(ROOT, f)):
                models[f] = read(os.path.join(ROOT, f))
            else:
                del models[f]
        save(models, breaks)
        sys.exit()
    places = [os.path.relpath(os.path.abspath(a), ROOT).replace("\\", "/") for a in args if not a.startswith("--")]
    wanted = [f for f in models if not places or "." in places or any(f == p or f.startswith(p + "/") for p in places)]
    bad = {f: b for f in wanted if (b := broken(f, models[f]))}
    for f, b in bad.items():
        print(f"BREAKS OLD WIRING {f}: " + "; ".join(b[:12]) + (f"; and {len(b) - 12} more" if len(b) > 12 else ""))
    if bad:
        sys.exit("Put the names back, or ask Kyle: only Kyle can approve a change to the engineering interface")
    if "--add" in args:
        before = len(models)
        for f in published():
            if os.path.exists(os.path.join(ROOT, f)):
                models[f] = read(os.path.join(ROOT, f))
        save(models, breaks)
        print(f"interface.json: {len(models)} models, {len(models) - before} new")
    else:
        print(f"{len(wanted)} models keep their engineering interface")
