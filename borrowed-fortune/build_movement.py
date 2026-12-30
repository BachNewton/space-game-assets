"""Adds the shared movement clips to the Pellin crew member and to the suit, then photographs them.

Run last:  python run_blender.py build_movement.py      (after build_character.py and build_eva_suit.py)

A Pellin rolls along with loose hips and big arms, a walk learnt in low gravity on decks that are never quite level.
"""
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]
from movement import build                       # noqa: E402

settings = json.load(open(os.path.join(HERE, "movement_settings.json"), encoding="utf-8"))
suit = {**settings, "stride": .95, "cadence": .85, "bounce": .9, "arm_swing": .45, "arm_out": 32, "elbow": 20, "sway": .9,
        "clips": {"Run": {"stoop": 4, "arm_swing": .35, "arm_out": 38, "run_stride": .8}, "Fall": {"arm_out": 40}, "Walk": {"arm_swing": .3}, "Talk": {"gesture_size": .7}, "Aim": {"energy": .8}}}
for name, how in (("pellin_crew", settings), ("pellin_eva", suit)):
    if os.environ.get("ONLY", name) != name:         # ONLY=pellin_eva redoes just the suit
        continue
    path = os.path.join(HERE, name + ".glb")
    build(path, path, how)
    print("BUILD OK movement", name)
