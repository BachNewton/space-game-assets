"""Writes liveries.json from the paints in civkit.py: python make_liveries.py"""
import ast
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
text = open(os.path.join(HERE, "civkit.py"), encoding="utf-8").read()
C = ast.literal_eval(re.search(r"^CULTURES = (\{.*?^\})", text, re.S | re.M)[1])


def paint(rgb):
    s = [12.92 * c if c <= .0031308 else 1.055 * c ** (1 / 2.4) - .055 for c in rgb]
    return {"linear": list(rgb), "hex": "#" + "".join(f"{round(255 * max(0, min(1, c))):02x}" for c in s)}


out = {
    "how": "Set the base color of the materials Livery and Livery_Trim, and the emission and base color of Drive_Light. Hide the part named Emblem to remove it. "
           "linear is for engines that work in linear light (glTF baseColorFactor, Blender); hex is the same paint in sRGB.",
    "files_are_painted_as": {"slow_and_certain": "compound-interest", "the_scenic_route": "open-horizon", "stubborn_ounce": "oathkeepers-anvil",
                             "kitchen_table": "borrowed-fortune", "nearest_hand": "long-winter", "every_half_hour": "second-memory"},
    "cultures": {k: {"people": n, "Livery": paint(a), "Livery_Trim": paint(b), "Drive_Light": paint(d)} for k, (n, a, b, d) in C.items()},
}
json.dump(out, open(os.path.join(HERE, "liveries.json"), "w"), indent=2)
print(len(C), "cultures")
