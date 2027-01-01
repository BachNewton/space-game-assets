"""Saves the finished models and textures as a GitHub release: one zip per folder, checked after the upload.
building-a-game.md goes with them, and the notes start with it and hold changes.md. The showcase site is updated in the same step, and only here:
the release stays a draft until the site has everything too.

    python tools/release.py v2 [--keep]     --keep leaves the zips in downloads/release-v2 afterwards

Commit and push first: the release is tied to the latest pushed commit. It stays a draft until every zip is confirmed.
Uses the BachNewton account of the GitHub command line without changing which account is active.
Pictures, films and Blender files are left out. Run it again with the same version to finish a broken upload.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO, LIMIT = "BachNewton/space-game-assets", 1.95e9          # GitHub takes files under 2 GB
SKIP = {".git", "renders", "test-renders", "video", "makehuman", "slots", "__pycache__", "downloads"}


def folders():
    found = {}
    for a, ds, fs in os.walk(ROOT):
        ds[:] = [d for d in ds if d not in SKIP]
        for f in fs:
            if f.endswith((".glb", ".png", ".jpg", ".npz", ".raw", ".exr", ".hdr", ".bin")):
                r = os.path.relpath(os.path.join(a, f), ROOT).replace(os.sep, "/")
                found.setdefault(r.split("/")[0], []).append(r)
    third = os.path.join(ROOT, "tools", "makehuman", "downloads")
    if os.path.isdir(third):
        found["third-party-makehuman"] = ["tools/makehuman/downloads/" + f for f in os.listdir(third)]
    moves = os.path.join(ROOT, "tools", "downloads")
    if os.path.isdir(moves):
        found["third-party-animations"] = [os.path.relpath(os.path.join(a, f), ROOT).replace(os.sep, "/") for a, _, fs in os.walk(moves) for f in fs]
    return found


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return "sha256:" + h.hexdigest()


def pack(name, files, out):
    path = os.path.join(out, name + ".zip")
    if not os.path.exists(path):
        part = path + ".part"
        with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
            for f in sorted(files):
                z.write(os.path.join(ROOT, f), f)
        os.replace(part, path)
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None and sorted(z.namelist()) == sorted(files), f"{name}: the zip doesn't match the folder, delete it and try again"
    assert os.path.getsize(path) < LIMIT, f"{name}.zip is too large for GitHub"
    return name + ".zip", digest(path)


def notes(tag):
    with open(os.path.join(ROOT, "changes.md"), encoding="utf-8") as f:
        changes = f.read().split("\n", 1)[1].strip()
    home = f"https://github.com/{REPO}/blob/{tag}/"
    return f"""**AI agents, and everyone who puts these into a game: read [building-a-game.md]({home}building-a-game.md) first.** It is attached below too. It says what to load, in which order, and what goes wrong easily.

The zips hold the finished models and textures, one zip per folder. The catalog, shaders, screens and guides are in Git. You need both, from the same release:

    git clone --depth 1 --branch {tag} https://github.com/{REPO}
    cd space-game-assets
    gh release download {tag} --repo {REPO} --dir downloads --pattern "*.zip"

Then unzip every file into that folder. Pictures, films and Blender files are not included.

Using these in a game or other project needs permission first: [LICENSE.md]({home}LICENSE.md).

## What changed

{changes}
"""


def main():
    tag, keep = sys.argv[1], "--keep" in sys.argv
    hold = os.path.join(ROOT, "tools", "slots", "hold")
    if os.path.exists(hold) and open(hold, encoding="utf-8").read().strip():
        sys.exit("NOT RELEASED: unfinished files are listed in tools/slots/hold. Finish them, or move them out of the repo, then remove their lines")
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "showcase", "models.py")], check=True, env=dict(os.environ, PYTHONUTF8="1"))
    if any([subprocess.run([sys.executable, os.path.join(ROOT, "tools", n), *a]).returncode for n, *a in (["game_guide.py", "--release"], ["clips.py"], ["interface.py"], ["ports.py"], ["grips.py"], ["zfight.py", "--published"], ["lod.py", "--missing"])]):
        sys.exit("NOT RELEASED: put right what is named above (models: tools/finish.py, building-a-game.md: tools/game_guide.py), then try again")
    env = dict(os.environ, GH_TOKEN=subprocess.run(["gh", "auth", "token", "--user", REPO.split("/")[0]], capture_output=True, text=True, check=True).stdout.strip())
    gh = lambda *a: subprocess.run(["gh", *a, "--repo", REPO], capture_output=True, text=True, encoding="utf-8", env=env)
    out = os.path.join(ROOT, "downloads", "release-" + tag)
    os.makedirs(out, exist_ok=True)
    with ThreadPoolExecutor(4) as ex:
        want = dict(ex.map(lambda kv: pack(*kv, out), folders().items()))
    shutil.copyfile(os.path.join(ROOT, "building-a-game.md"), os.path.join(out, "building-a-game.md"))          # the guide for whoever builds the game
    want["building-a-game.md"] = digest(os.path.join(out, "building-a-game.md"))
    print("PACKED", len(want), "files", round(sum(os.path.getsize(os.path.join(out, n)) for n in want) / 1e6), "MB", flush=True)

    def have():
        r = gh("release", "view", tag, "--json", "assets,isDraft")
        return json.loads(r.stdout) if r.returncode == 0 else None
    if have() is None:
        r = gh("release", "create", tag, "--draft", "--target", "main", "--title", tag, "--notes", notes(tag))
        assert r.returncode == 0, r.stderr
    up = {a["name"]: a.get("digest") for a in have()["assets"]}

    def send(n):
        for _ in range(3):
            r = gh("release", "upload", tag, os.path.join(out, n), "--clobber")
            if r.returncode == 0:
                print("UPLOADED", n, flush=True)
                return
        print("FAILED", n, r.stderr.strip()[-300:], flush=True)
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(send, [n for n in want if up.get(n) != want[n]]))
    up = {a["name"]: a.get("digest") for a in have()["assets"]}
    bad = [n for n in want if up.get(n) != want[n]]
    if bad:
        sys.exit("NOT CONFIRMED, still a draft: " + ", ".join(bad))
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "showcase", "publish.py")], check=True)          # the site shows what the release holds
    r = gh("release", "edit", tag, "--draft=false")
    assert r.returncode == 0, r.stderr
    print("RELEASED", tag, len(want), "files, every checksum confirmed", flush=True)
    if not keep:
        for n in want:
            os.remove(os.path.join(out, n))
        os.rmdir(out)


if __name__ == "__main__":
    main()
