"""python web.py [--upload] : makes the showcase website from what build.py collected: stills and live 3D models. pages.py writes its pages.

The pages and pictures go to downloads/site, for GitHub Pages. The models in downloads/models go on
the free Cloudflare host with models.py --deploy. Every link is checked, with exact upper and lower case, as web servers need.
--local reads models from this computer (tools/showcase/serve.py). --upload saves the site as site.zip in the "showcase" release
and starts the Pages workflow. Safe to run again.
"""
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import unquote

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pages import Site                                               # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SRC = os.path.join(os.path.expanduser("~"), "Downloads", "Starship Universe Showcase")
OUT, HOSTED = os.path.join(ROOT, "downloads", "site"), os.path.join(ROOT, "downloads", "models")
REPO = "BachNewton/space-game-assets"
HOST = "http://127.0.0.1:8918/" if "--local" in sys.argv else "https://space-game-assets.shipwright-studios.workers.dev/"
every = lambda d: {os.path.relpath(os.path.join(a, f), d).replace(os.sep, "/") for a, _, fs in os.walk(d) for f in fs}


def fresh(s, d):
    os.makedirs(os.path.dirname(d), exist_ok=True)
    return os.path.exists(d) and os.path.getmtime(d) >= os.path.getmtime(s) and os.path.getsize(d)


def put(r):
    s, d = os.path.join(SRC, r), os.path.join(OUT, r)
    if not fresh(s, d):
        shutil.copy2(s, d)


def engine():
    """The engine that plays the effects, as the page of effects loads it: tools/effect_view's scripts, and what they read from effects/ and the catalog as one script."""
    view, read = os.path.join(ROOT, "tools", "effect_view"), lambda *a: open(os.path.join(ROOT, *a), encoding="utf-8").read()
    names, cat = json.loads(read("tools", "effect_view", "names.json")), json.loads(read("catalog", "catalog.json"))["entries"]
    used = {k: {a: v[a] for a in ("kind", "culture", "size_m", "files", "clips") if a in v} for k, v in cat.items() if v.get("kind") == "person" or re.search(r"_(ship|shuttle|ranged_weapon)$", k)}
    for v in used.values():
        v["files"] = {"model": v["files"]["model"]} if v.get("files", {}).get("model") else {}
        v["clips"] = {"FTL_Charge": v["clips"]["FTL_Charge"]} if "FTL_Charge" in v.get("clips", {}) else {}
    data = dict(shaders={n: read("effects", "shaders", n + ".glsl") for n in names["shaders"]}, data={n: json.loads(read("effects", n + ".json")) for n in names["data"]}, cat=used)
    out = {f"viewer/effect/{f}": read("tools", "effect_view", f) for f in sorted(os.listdir(view)) if f.endswith(".js") and f != "effects.js"}
    return out | {"viewer/effect/data.js": "export default " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"}


ENGINE = engine()
SURFACES = [f"viewer/effect/{n}_{k}.jpg" for n in ("painted", "cast", "canvas") for k in ("color", "normal")]      # what the effects hit, in their plain scenes
site = Site(HOST)
made = site.pages()
# browsers keep files for a while: the version in the address makes a page always load the script and style it was made with
OWN = sorted(f"{part}/{f}" for part in ("viewer", "site") for f in every(os.path.join(HERE, part)) if f.endswith((".js", ".css")) and "three/" not in f)
VERSION = hashlib.sha1(b"".join(open(os.path.join(HERE, f), "rb").read() for f in OWN) + "".join(ENGINE.values()).encode()).hexdigest()[:8]
made = {r: re.sub(r'((?:href|src)="[^":]*(?:%s))"' % "|".join(map(re.escape, OWN)), rf'\1?v={VERSION}"', text) for r, text in made.items()}
files = {f for f in every(SRC) if not f.endswith((".mp4", ".html"))} | set(made)
for r, text in made.items():
    os.makedirs(os.path.dirname(os.path.join(OUT, r)), exist_ok=True)
    open(os.path.join(OUT, r), "w", encoding="utf-8", newline="\n").write(text)
with ThreadPoolExecutor(6) as ex:
    list(ex.map(put, [f for f in files if not f.endswith(".html")]))
for part in ("viewer", "site"):
    shutil.copytree(os.path.join(HERE, part), os.path.join(OUT, part), dirs_exist_ok=True)
for f in SURFACES:
    os.makedirs(os.path.dirname(os.path.join(OUT, f)), exist_ok=True)
    shutil.copy2(os.path.join(ROOT, "shared", "materials", os.path.basename(f)), os.path.join(OUT, f))
for f in OWN + list(ENGINE):
    text = ENGINE.get(f) or open(os.path.join(HERE, f), encoding="utf-8").read()
    os.makedirs(os.path.dirname(os.path.join(OUT, f)), exist_ok=True)
    open(os.path.join(OUT, f), "w", encoding="utf-8", newline="\n").write(re.sub(r"""(['"]\.\.?/[^'"?]+\.js)(['"])""", rf"\1?v={VERSION}\2", text))
keep = files | set(ENGINE) | set(SURFACES) | {f"{part}/{f}" for part in ("viewer", "site") for f in every(os.path.join(HERE, part))}
for r in every(OUT) - keep:
    os.remove(os.path.join(OUT, r))
have, hosted, links, bad = every(OUT), every(HOSTED), 0, []
for r in have:
    if r.endswith(".html"):
        for u in re.findall(r'(?:href|src)="([^"]+)"', open(os.path.join(OUT, r), encoding="utf-8").read()):
            u = unquote(html.unescape(u)).split("#")[0].split("?")[0]
            if u.startswith(HOST):
                links += 1
                bad += [] if u[len(HOST):] in hosted else [(r, u)]
            elif u and not u.startswith("http"):
                links += 1
                if os.path.normpath(os.path.join(os.path.dirname(r), u)).replace(os.sep, "/") not in have:
                    bad.append((r, u))
size = sum(os.path.getsize(os.path.join(OUT, r)) for r in have)
print(f"SITE {len(have)} files, {size / 1e6:.0f} MB; {links} links checked, broken: {bad[:5]}", flush=True)
assert not bad and size < 9e8
if "--upload" in sys.argv:
    assert "--local" not in sys.argv
    z = os.path.join(ROOT, "downloads", "site.zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_STORED) as f:
        for r in sorted(have):
            f.write(os.path.join(OUT, r), r)
    env = dict(os.environ, GH_TOKEN=subprocess.run(["gh", "auth", "token", "--user", REPO.split("/")[0]], capture_output=True, text=True, check=True).stdout.strip())
    gh = lambda *a, check=True: subprocess.run(["gh", *a, "--repo", REPO], env=env, check=check)
    if gh("release", "view", "showcase", "--json", "name", check=False).returncode:
        gh("release", "create", "showcase", "--latest=false", "--prerelease", "--title", "Showcase website", "--notes", "The files behind the showcase website. The models are in the newest numbered release.")
    gh("release", "upload", "showcase", z, "--clobber")
    gh("workflow", "run", "pages.yml")
    os.remove(z)
