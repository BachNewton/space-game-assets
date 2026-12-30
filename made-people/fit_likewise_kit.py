"""Makes the kit's skirts follow the legs and keeps soles flat, the same way the shared movement tool does for whole characters. Plain Python."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import movement as mv

mv.Rig._proportions = lambda self: None               # these files have no head to measure, and the weights need no measuring

for name in sys.argv[1:] or ["uniform", "cardigan", "tunic", "dungarees", "field"]:
    path = os.path.join(HERE, "raw", f"kit_{name}.glb")
    glb = mv.Glb(path)
    s = {**mv.DEFAULTS, "hem_fix": 1.0}
    mv.Rig(glb, s).fix_weights(s["sole_fix"], s["hem_fix"])
    glb.save(path)
    print("FITTED", name)
