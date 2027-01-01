"""Builds the 39 goods, each as one unit that a player can hold or stand beside.  python make.py goods [name ...]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if "--list" in sys.argv:                                               # without Blender
    import re
    sys.exit(print(*[n for f in ("goods_a.py", "goods_b.py") for n in re.findall(r"^def (\w+)\(\):", open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f)).read(), re.M)]))
import goods_a  # noqa: E402
import goods_b  # noqa: E402
import kit  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ALL = {k: f for m in (goods_a, goods_b) for k, f in vars(m).items() if callable(f) and getattr(f, "__module__", "") == m.__name__ and k not in ("rag", "sack", "steel", "rubber")}


def make(n):
    for m in (goods_a, goods_b):
        m.OUT = os.path.join(HERE, "goods", n + ".glb")
    ALL[n]()
    kit.finish()


if __name__ == "__main__":
    kit.build([a for a in sys.argv if a in ALL] or list(ALL), make)
