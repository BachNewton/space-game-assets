"""Makes the models of trade/ and mining/ in separate steps, so that none holds a place in the queue while it waits for another:
shapes in Blender (several runs, in the line of run_blender.py that doesn't wait for the graphics card), textures on the graphics card (one painter for everything, outside the queue), pictures in Blender (one run).

    python make.py goods|keepsakes|money|containers|loads|market|tags [name ...]        in trade/
    python ../trade/make.py deposits|materials|tools [name ...]          in mining/
    options: --jobs <n> Blender runs at once (3); --paint only paints again; --shape only builds the shapes;
             --look "<folder>|<options of look.py>" also takes pictures

Names are those of the files. Without names it makes all of that kind.
"""
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BLENDER = [sys.executable, os.path.join(ROOT, "tools", "run_blender.py")]
WHERE = dict(goods="trade", keepsakes="trade", money="trade", containers="trade", loads="trade", market="trade", tags="trade", deposits="mining", materials="mining", tools="mining")
RAW = os.environ.get("TRADE_TMP") or os.path.join(tempfile.gettempdir(), "trade_raw")


def run(args, **env):
    p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONUTF8="1", **env))
    for l in p.stdout:
        if l.startswith(("BUILT", "PAINTED", "  PRINT", "Traceback", "  File", "    ", "SHOT", "[queue] waited")) and "blender.exe" not in l or "Error" in l:
            print(l.rstrip(), flush=True)
    return p.wait()


def paint(files):
    """Waits until these are painted. Starts the painter, unless one is at work that will come to them."""
    while any(os.path.exists(f + e) for f in files for e in (".todo", ".painting")):
        if not os.path.exists(os.path.join(RAW, "stop")):                # somebody has asked the painter to rest (bake.py)
            run([sys.executable, os.path.join(HERE, "bake.py"), RAW])
        time.sleep(2)


def main():
    a = sys.argv[1:]
    jobs = int(a.pop(a.index("--jobs") + 1)) if "--jobs" in a else 3
    look = a.pop(a.index("--look") + 1) if "--look" in a else ""
    only = [x for x in a if x.startswith("--")]
    kind, *names = [x for x in a if not x.startswith("--")]
    raw = os.path.join(RAW, kind)
    os.makedirs(raw, exist_ok=True)
    script = os.path.join(ROOT, WHERE[kind], kind + ".py")
    names = names or subprocess.run([sys.executable, script, "--list"], capture_output=True, text=True, env=dict(os.environ, PYTHONUTF8="1")).stdout.split()
    files, t = [os.path.join(raw, n) for n in names], time.time()
    for f in files:
        if os.path.exists(f + ".painted"):
            os.remove(f + ".painted")
    if "--paint" in only:
        for f in files:
            open(f + ".todo", "w").close()
    else:
        if kind == "deposits":
            run([*BLENDER, "--python", script, "--grids", *names], TRADE_TMP=raw)      # the graphics card works out the rocks, then Blender makes the models
        with ThreadPoolExecutor(jobs) as pool:
            list(pool.map(lambda g: run([*BLENDER, "--shape", script, *g], TRADE_TMP=raw), [names[i::jobs] for i in range(jobs) if names[i::jobs]]))
    if "--shape" not in only:
        paint(files)
        if look:
            run([*BLENDER, os.path.join(HERE, "look.py"), *look.split("|"), *[os.path.join(ROOT, WHERE[kind], kind, n + ".glb") for n in names]])
    made = lambda f: os.path.getmtime(f) >= t - 1 if os.path.exists(f) else False      # noqa: E731    an older file is no proof
    bad = [n for n, f in zip(names, files) if not made(f + (".json" if "--shape" in only else ".painted"))]
    print(f"{kind}: {len(names) - len(bad)} of {len(names)} in {time.time() - t:.0f} s" + (f", FAILED: {' '.join(bad)}" if bad else ""))
    sys.exit(bool(bad))


main()
