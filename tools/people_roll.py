"""Rolls people from a kit: the reference for how a game should do it. Plain Python, no Blender.

    python people_roll.py <people-kit folder> [count] [seed] [group]      writes people.json, a sample crew

group is one of the kit's groups, such as crew, away_team or civilians.
"""
import json
import os
import random
import sys


def pick(r, table):
    """One name from a list, or from {name: weight}."""
    if isinstance(table, dict):
        table = {k: (v.get("weight", 1) if isinstance(v, dict) else v) for k, v in table.items()}
        return r.choices(list(table), list(table.values()))[0]
    return r.choice(list(table))


def roll(kit, r, group):
    g = kit["groups"][group]
    face = pick(r, kit["faces"])
    f = kit["faces"][face]
    tone = pick(r, kit["skin_tones"])
    styles = {k: v.get("weight", 1) for k, v in kit["hair"].items() if (not f.get("hair") or k in f["hair"]) and (not g.get("hair") or k in g["hair"])}
    outfits = g["outfits"] if isinstance(g["outfits"], dict) else dict.fromkeys(g["outfits"], 1)
    goes = lambda hair: {k: v for k, v in outfits.items() if hair not in kit["outfits"][k].get("not_hair", [])}
    styles = {k: v for k, v in styles.items() if goes(k)}        # only haircuts that go with something this group wears
    hair = pick(r, styles) if styles else None
    colors = kit["skin_tones"][tone]["hair_colors"]
    old = f.get("age") == "old"
    color = pick(r, {k: v for k, v in colors.items() if (k in kit.get("old_hair_colors", [])) == old} or colors)
    extras = [k for k, v in kit["face_extras"].items() if r.random() < v.get("chance", .2) and (not v.get("faces") or face in v["faces"])]
    seen, kept = set(), []
    for k in extras:                                             # one of each slot: one beard, one earring
        slot = kit["face_extras"][k].get("slot", k)
        if slot not in seen:
            seen.add(slot)
            kept.append(k)
    outfit = pick(r, goes(hair))
    o = kit["outfits"][outfit]
    role = pick(r, o["roles"]) if o.get("roles") else None
    dyes = dict(o["roles"][role]["dyes"]) if role else {}
    for m, choices in o.get("dyes", {}).items():
        dyes.setdefault(m, pick(r, choices))
    gear, slots = [], set()
    for k, chance in g.get("gear", {}).items():
        it = kit["gear"][k]
        if r.random() < chance and it.get("slot", k) not in slots and outfit not in it.get("not_with", []) and not (it.get("hides_hair") and hair and kit["hair"][hair].get("no_hat")):
            gear.append(k)
            slots.add(it.get("slot", k))
    for k in gear:                                               # a hat swaps the haircut for one that fits under it
        if kit["gear"][k].get("hides_hair"):
            under = kit["gear"][k].get("hair_under")
            hair = under if under and hair and kit["hair"][hair]["node"] and (not f.get("hair") or under in f["hair"]) else None
    build = f.get("build") or kit["build"]
    lo, hi = f.get("height") or kit["height"]
    shape = {k: round(max(0, min(1, r.gauss(m, s))), 2) for k, (m, s) in build.items()}
    if shape.get("Slim", 0) and shape.get("Broad", 0):           # the two are opposites
        shape["Slim" if shape["Slim"] < shape["Broad"] else "Broad"] = 0
    return dict(face=face, hair=hair, hair_color=color, skin_tone=tone, face_extras=kept, outfit=outfit, role=role, dyes=dyes, rank=r.choice(o["rank_choices"]) if o.get("rank_choices") else 0,
                gear=gear, shape=shape, height=round(max(lo, min(hi, r.gauss((lo + hi) / 2, (hi - lo) / 4))), 3))


def crew(kit, count, seed=1, group="crew"):
    """Rolls a group in which nobody looks like anyone else until the kit runs out of faces and haircuts."""
    r, out, used = random.Random(seed), [], {}
    for _ in range(count):
        tries = [roll(kit, r, group) for _ in range(12)]
        def seen(p):
            return 3 * used.get((p["face"], p["hair"]), 0) + used.get(p["face"], 0) + .6 * used.get(("hair", p["hair"]), 0) + .5 * used.get(("tone", p["skin_tone"]), 0) + .5 * used.get(("outfit", p["outfit"]), 0) + .5 * used.get(str(p["dyes"]), 0)
        p = min(tries, key=seen)
        for k in ((p["face"], p["hair"]), p["face"], ("hair", p["hair"]), ("tone", p["skin_tone"]), ("outfit", p["outfit"]), str(p["dyes"])):
            used[k] = used.get(k, 0) + 1
        out.append(p)
    return out


if __name__ == "__main__":
    folder = sys.argv[1]
    kit = json.load(open(os.path.join(folder, "kit.json"), encoding="utf-8"))
    n, seed = int(sys.argv[2]) if len(sys.argv) > 2 else 24, int(sys.argv[3]) if len(sys.argv) > 3 else 1
    groups = sys.argv[4:] or list(kit["groups"])
    json.dump({g: crew(kit, n, seed, g) for g in groups}, open(os.path.join(folder, "people.json"), "w"), indent=1)
    print("ROLLED", n, "people for each of", groups)
