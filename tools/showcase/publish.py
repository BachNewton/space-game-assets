"""Puts everything on the showcase site. tools/release.py runs it, so that the site and the newest release always show the same.

    python tools/showcase/publish.py --check     lists models and pages that are new or changed since the site was last published
    python tools/showcase/publish.py             rebuilds the pages, uploads the models, and publishes the site
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
HOST = "https://space-game-assets.shipwright-studios.workers.dev/"
run = lambda name, *a: subprocess.run([sys.executable, os.path.join(HERE, name), *a], check=True, env=dict(os.environ, PYTHONUTF8="1"))

if "--check" in sys.argv:
    run("models.py")
    def files(read):
        sky = read("sky.json")
        return {m["file"]: m for m in read("models.json") + sky.get("nebulae", []) + [dict(file=f, sum=s) for f, s in sky.get("sums", {}).items()]}

    def online(name):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(HOST + name, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 404 and name == "sky.json":
                return {}
            raise

    ours = files(lambda name: json.load(open(os.path.join(HERE, "..", "..", "downloads", "models", name), encoding="utf-8")))
    site = files(online)
    new, gone = [f for f in ours if f not in site], [f for f in site if f not in ours]
    changed = [f for f in ours if f in site and ours[f]["sum"] != site[f].get("sum")]
    for title, files in (("NOT ON THE SITE", new), ("CHANGED", changed), ("ON THE SITE, NOT HERE", gone)):
        print(f"{title}: {len(files)}", *files[:40], sep="\n  ")
    run(os.path.join("..", "game_guide.py"))
    run(os.path.join("..", "lod.py"), "--missing")
    sys.exit(1 if new or changed or gone else 0)
run("build.py")
run(os.path.join("..", "game_guide.py"))                            # the guide for agents has to match what goes online
run(os.path.join("..", "lod.py"), "--missing")                       # says what lacks lighter versions, and stops when one of them has holes
run("models.py", "--deploy")
run("web.py", "--upload")
run(os.path.join("..", "interface.py"), "--add")                     # what is public may be wired up, so from now on it has to stay
print("PUBLISHED. The page is live once the 'Showcase website' workflow on GitHub has finished.")
