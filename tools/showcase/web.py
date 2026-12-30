"""python web.py [--upload] : makes the showcase website from the one build.py made: stills, looping films and live 3D models.

The pages and pictures go to downloads/site, for GitHub Pages. The films (720p, low orbit 1080p) go beside the models in downloads/models, which
models.py --deploy puts on the free Cloudflare host. Every link is checked, with exact upper and lower case, as web servers need.
--local reads models and films from this computer (tools/showcase/serve.py). --upload saves the site as site.zip in the "showcase" release
and starts the Pages workflow. Safe to run again.
"""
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
from data import OTHERS, SETS                                        # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SRC = os.path.join(os.path.expanduser("~"), "Downloads", "Starship Universe Showcase")
OUT, HOSTED = os.path.join(ROOT, "downloads", "site"), os.path.join(ROOT, "downloads", "models")
LIMIT = 25 * 2 ** 20                                                 # the host takes files up to this size
REPO = "BachNewton/space-game-assets"
HOST = "http://127.0.0.1:8918/" if "--local" in sys.argv else "https://space-game-assets.shipwright-studios.workers.dev/"
FOLDERS = [s[0] for s in SETS] + [o[0] for o in OTHERS]
every = lambda d: {os.path.relpath(os.path.join(a, f), d).replace(os.sep, "/") for a, _, fs in os.walk(d) for f in fs}
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def swap(text, old, new):
    assert old in text, old
    return text.replace(old, new)


def live(which, picture, title, first=""):
    return (f'<section class="live" id="live" data-set="{which}"{f" data-first={first}" if first else ""}><h2>{title}</h2><div class="stage"><img src="{picture}" alt=""><button type="button" class="open" disabled>Open in 3D</button></div>'
            '<div class="bar"><span class="say" role="status">Finding the models</span><button type="button" class="full">Full screen</button></div><div class="pick"></div><div class="clips" hidden></div></section>')


def page(r):
    t = open(os.path.join(SRC, r), encoding="utf-8").read()
    up = "../" if "/" in r else ""
    head = f'<meta name="models" content="{HOST}"><link rel="stylesheet" href="{up}viewer/viewer.css"><script type="importmap">{{"imports":{{"three":"./{up}viewer/three/three.module.js","three/addons/":"./{up}viewer/three/addons/"}}}}</script><script type="module" src="{up}viewer/viewer.js"></script></head>'
    if r == "engineer-notes.html":
        t = re.sub(r"<li>This folder holds pictures and films\..*?</li>", f'<li>The finished models are zip files, one per culture, on the <a href="https://github.com/{REPO}/releases/latest">release page</a>. The 3D views on this site use the same files.</li>', t)
        assert "release page" in t
        return t
    t = swap(t, "</head>", head)
    if r == "index.html":
        t = re.sub(r"<section><h2>Highlights</h2>.*?</section>", "", t)
        hero = re.search(r'class="card"[^>]*><img loading="lazy" src="([^"]+)"', t).group(1).replace("Thumbnails", "Pictures")
        t = swap(t, "<section><h2>The cultures</h2>", live("ships", hero, "Turn a ship around") + "<section><h2>The cultures</h2>")
        t = swap(t, "before loading any models.", f'before loading any models. The models and scripts are <a href="https://github.com/{REPO}">on GitHub</a>.')
        return re.sub(r"\d+ pictures and \d+ films are here", lambda m: m[0].replace("films", "looping films"), t)
    n = int(r[:2])
    hero = re.search(r'<header class="set"><img src="([^"]+)"', t).group(1)

    def loop(m):
        file = html.unescape(m.group(1))
        to = f"films/{n:02d}/{slug(file[:-4])}.mp4"
        films.append((r.split("/")[0] + "/Films/" + file, to, r.split("/")[0] + "/Posters/" + slug(file[:-4]) + ".jpg"))
        return f'<video class="loop" controls muted loop playsinline preload="none" poster="Posters/{slug(file[:-4])}.jpg" src="{HOST}{to}"></video>'
    t = re.sub(r'<video controls preload="metadata" src="Films/([^"]+?)#t=3"></video>', loop, t)
    t = t.replace('<section id="films"><h2>Films</h2>', '<section id="films"><h2>In motion</h2>').replace('<a href="#films">Films</a>', '<a href="#live">In 3D</a><a href="#films">In motion</a>')
    return re.sub(r'(</dl>|<main>)(?=<nav class="jump">|<section)', lambda m: m[0] + live(FOLDERS[n - 1], hero, "In 3D"), t, count=1)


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


films, files = [], {f for f in every(SRC) if not f.endswith(".mp4")}
for r in sorted(f for f in files if f.endswith(".html")):
    os.makedirs(os.path.dirname(os.path.join(OUT, r)), exist_ok=True)
    text = page(r)
    open(os.path.join(OUT, r), "w", encoding="utf-8", newline="\n").write(text)
with ThreadPoolExecutor(6) as ex:
    list(ex.map(put, [f for f in files if not f.endswith(".html")]))
    list(ex.map(film, films))
shutil.copytree(os.path.join(HERE, "viewer"), os.path.join(OUT, "viewer"), dirs_exist_ok=True)
keep = files | {f[2] for f in films} | {"viewer/" + f for f in every(os.path.join(HERE, "viewer"))}
for r in every(OUT) - keep:
    os.remove(os.path.join(OUT, r))
for r in {x for x in every(HOSTED) if x.startswith("films/")} - {f[1] for f in films}:
    os.remove(os.path.join(HOSTED, r))
have, hosted, links, bad = every(OUT), every(HOSTED), 0, []
for r in have:
    if r.endswith(".html"):
        for u in re.findall(r'(?:href|src|poster)="([^"]+)"', open(os.path.join(OUT, r), encoding="utf-8").read()):
            u = unquote(html.unescape(u)).split("#")[0]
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
