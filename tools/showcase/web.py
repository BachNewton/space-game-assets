"""python web.py [--upload] : makes the showcase website from what build.py collected: stills, looping films and live 3D models. pages.py writes its pages.

The pages and pictures go to downloads/site, for GitHub Pages. The films (720p, low orbit 1080p) go beside the models in downloads/models, which
models.py --deploy puts on the free Cloudflare host. Every link is checked, with exact upper and lower case, as web servers need.
--local reads models and films from this computer (tools/showcase/serve.py). --upload saves the site as site.zip in the "showcase" release
and starts the Pages workflow. Safe to run again.
"""
import hashlib
import html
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
LIMIT = 25 * 2 ** 20                                                 # the host takes files up to this size
REPO = "BachNewton/space-game-assets"
HOST = "http://127.0.0.1:8918/" if "--local" in sys.argv else "https://space-game-assets.shipwright-studios.workers.dev/"
every = lambda d: {os.path.relpath(os.path.join(a, f), d).replace(os.sep, "/") for a, _, fs in os.walk(d) for f in fs}


def fresh(s, d):
    os.makedirs(os.path.dirname(d), exist_ok=True)
    return os.path.exists(d) and os.path.getmtime(d) >= os.path.getmtime(s) and os.path.getsize(d)


def film(f):
    src, to, poster = (os.path.join(b, x) for b, x in zip((SRC, HOSTED, OUT), f))
    if fresh(src, to):
        pass
    elif "low-orbit" not in to:                                      # the 3D models show the detail: clips are kept light
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", "scale=-2:'min(720,ih)':flags=lanczos", "-c:v", "libx264", "-preset", "medium", "-threads", "3", "-crf", "21",
                        "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", to], check=True, stdin=subprocess.DEVNULL)
    elif os.path.getsize(src) < LIMIT:                               # ground detail the 3D view doesn't have: untouched
        shutil.copy2(src, to)
    else:                                         # over the host's limit: as many bits as fit, still full size
        long = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src], capture_output=True, text=True).stdout)
        log = to[:-4]
        for n, out in (("1", ["-f", "null", os.devnull]), ("2", ["-movflags", "+faststart", to])):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-c:v", "libx264", "-preset", "medium", "-threads", "4", "-b:v", str(int(LIMIT * .92 * 8 / long)), "-pix_fmt", "yuv420p", "-an",
                            "-pass", n, "-passlogfile", log, *out], check=True, stdin=subprocess.DEVNULL)
        for end in ("-0.log", "-0.log.mbtree"):
            os.path.exists(log + end) and os.remove(log + end)
    if not fresh(src, poster):
        at = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src], capture_output=True, text=True).stdout) * .4
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{at:.2f}", "-i", src, "-frames:v", "1", "-vf", "scale=960:-2", "-q:v", "3", poster], check=True, stdin=subprocess.DEVNULL)


def put(r):
    s, d = os.path.join(SRC, r), os.path.join(OUT, r)
    if not fresh(s, d):
        shutil.copy2(s, d)


site = Site(HOST)
made, films = site.pages(), site.films
# browsers keep files for a while: the version in the address makes a page always load the script and style it was made with
OWN = sorted(f"{part}/{f}" for part in ("viewer", "site") for f in every(os.path.join(HERE, part)) if f.endswith((".js", ".css")) and "three/" not in f)
VERSION = hashlib.sha1(b"".join(open(os.path.join(HERE, f), "rb").read() for f in OWN)).hexdigest()[:8]
made = {r: re.sub(r'((?:href|src)="[^":]*(?:%s))"' % "|".join(map(re.escape, OWN)), rf'\1?v={VERSION}"', text) for r, text in made.items()}
files = {f for f in every(SRC) if not f.endswith((".mp4", ".html"))} | set(made)
for r, text in made.items():
    os.makedirs(os.path.dirname(os.path.join(OUT, r)), exist_ok=True)
    open(os.path.join(OUT, r), "w", encoding="utf-8", newline="\n").write(text)
with ThreadPoolExecutor(6) as ex:
    list(ex.map(put, [f for f in files if not f.endswith(".html")]))
    list(ex.map(film, films))
for part in ("viewer", "site"):
    shutil.copytree(os.path.join(HERE, part), os.path.join(OUT, part), dirs_exist_ok=True)
for f in OWN:
    text = open(os.path.join(OUT, f), encoding="utf-8").read()
    open(os.path.join(OUT, f), "w", encoding="utf-8", newline="\n").write(re.sub(r"""(['"]\.\.?/[^'"?]+\.js)(['"])""", rf"\1?v={VERSION}\2", text))
keep = files | {f[2] for f in films} | {f"{part}/{f}" for part in ("viewer", "site") for f in every(os.path.join(HERE, part))}
for r in every(OUT) - keep:
    os.remove(os.path.join(OUT, r))
for r in {x for x in every(HOSTED) if x.startswith("films/")} - {f[1] for f in films}:
    os.remove(os.path.join(HOSTED, r))
have, hosted, links, bad = every(OUT), every(HOSTED), 0, []
for r in have:
    if r.endswith(".html"):
        for u in re.findall(r'(?:href|src|poster)="([^"]+)"', open(os.path.join(OUT, r), encoding="utf-8").read()):
            u = unquote(html.unescape(u)).split("#")[0].split("?")[0]
            if u.startswith(HOST):
                links += 1
                bad += [] if u[len(HOST):] in hosted else [(r, u)]
            elif u and not u.startswith("http"):
                links += 1
                if os.path.normpath(os.path.join(os.path.dirname(r), u)).replace(os.sep, "/") not in have:
                    bad.append((r, u))
size = sum(os.path.getsize(os.path.join(OUT, r)) for r in have)
big = max(os.path.getsize(os.path.join(HOSTED, f[1])) for f in films)
print(f"SITE {len(have)} files, {size / 1e6:.0f} MB; {len(films)} films, largest {big / 2 ** 20:.1f} MiB; {links} links checked, broken: {bad[:5]}", flush=True)
assert not bad and size < 9e8 and big < LIMIT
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
