"""Writes the worlds into weather.json: which weather each body of each home system has, worked out from its kind, temperature, gravity and air.

    python effects/measure_weather.py          run it again after changing a system (tools/star_system.py) and then tools/catalog.py
"""
import glob
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CALM = {"Stillhammer"}                                                 # worlds whose story says that they have no storms


def weather(kind, celsius, gravity, air, clouds):
    """Returns the usual state and the others, or None where there is no air to have weather in."""
    if kind in ("gas", "icegiant"):
        return dict(usual="haze", other=["lightning"], about="Inside its clouds. There is no ground")
    if kind == "lava":
        return dict(usual="ash", other=[]) if not air else dict(usual="ash", other=["lightning"])
    if not air:
        return None
    wet = kind in ("living", "ocean")
    if wet and celsius > 3:
        return dict(usual="clear" if clouds < .55 else "fog", other=["rain", "lightning", "fog"] if clouds < .55 else ["rain", "lightning"])
    if wet or kind == "ice":
        return dict(usual="clear" if clouds < .4 else "snow", other=["snow", "fog"] if clouds < .4 else ["fog"])
    if kind == "desert":
        return dict(usual="clear", other=["sandstorm"]) if celsius > -30 else dict(usual="clear", other=["sandstorm", "fog"])
    return None


def main():
    path = os.path.join(HERE, "weather.json")
    worlds = {}
    told = json.load(open(os.path.join(ROOT, "catalog", "catalog.json"), encoding="utf8"))["entries"].values()
    has_air = {e["name"]: e["values"]["air"] != "none" for e in told if e["kind"] == "world"}
    for f in sorted(glob.glob(os.path.join(ROOT, "*", "home-system", "system_data.json"))):
        data, folder = json.load(open(f, encoding="utf8")), os.path.dirname(f)
        source = next(json.load(open(x, encoding="utf8")) for x in glob.glob(os.path.join(folder, "*.json")) if not x.endswith("system_data.json"))
        looks = {}

        def read(b):
            looks[b["name"]] = b
            for m in b.get("moons") or []:
                read(m)

        def add(b):
            look = looks[b["name"]].get("look", {})
            air = has_air[b["name"]] and b["kind"] not in ("gas", "icegiant")
            w = weather(b["kind"], b["mean_temperature_c"], b["gravity_g"], air, look.get("clouds", .4 if b["kind"] == "living" else 0))
            if b["name"] in CALM:
                w["other"] = [x for x in w["other"] if x != "lightning"]
            if w:
                worlds[os.path.splitext(os.path.basename(b["model"]))[0]] = dict(system=data["system"], name=b["name"], kind=b["kind"], air=air, celsius=round(b["mean_temperature_c"]), gravity_g=round(b["gravity_g"], 2), **w)
            for m in b.get("moons") or []:
                add(m)

        for b in source["bodies"]:
            read(b)
        for b in data["planets"]:
            add(b)
    text = open(path, encoding="utf8").read()
    lines = ",\n".join(f"   {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in worlds.items())
    text = re.sub(r'"worlds": \{.*?\n  \}', lambda m: '"worlds": {\n' + lines + "\n  }", text, flags=re.S)
    json.loads(text)
    open(path, "w", encoding="utf8", newline="\n").write(text)
    print(len(worlds), "worlds with weather")


if __name__ == "__main__":
    main()
