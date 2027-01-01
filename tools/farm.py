"""Hands processor work to GitHub's free runners, and puts the results in place here.

    import farm
    failed = farm.run("lighter-versions", jobs, check)       packs, uploads, starts, waits, fetches, checks. Returns {number of the job: what went wrong};
                                                             a dictionary given as said gets {number of the job: what its script said}.
                                                             long=True for what nobody waits for: it leaves some computers free for short work
    python tools/run_blender.py tools/<script> <arguments> --farm        any script of ours, there instead of here: command(), below, finds out which files it needs
    python tools/farm.py                                     lists the batches that are not finished
    python tools/farm.py --fetch <batch>                     waits for a batch and puts its results in place, when whoever started it is gone

A batch is a list of jobs, each a dictionary. Every path in it is as the scripts see it there, from the folder that holds tools/, with forward slashes:
    script   a script in tools/, or one of the files below
    args     its arguments
    blender  True runs it inside Blender, through soft_glow.py as run_blender.py does. Scripts that start run_blender.py themselves work too
    files    {path there: file here, or the bytes of one}. What lies in the repo should keep its place, because many tools read a thing's kind from its path
    out      {path there: where it goes here}. A job is good only when it ends well and all of these exist
    below    {folder there: folder here}. Every file that is new or changed in them afterwards comes back too
    fine     exit codes that are no mishap, such as [0, 1] for a check that answers with 1. Without it, [0]
    cost     how much work it is against the others, such as its triangles. Without it, the size of its files

The work is .github/workflows/build.yml, and farm_run.py does it there: 4 jobs at once on each of up to PARTS computers, with the same Blender as here and no graphics card.
All Python files of tools/ go along as they are now, so changes that are not committed count too. Nothing is taken from the repository.
What goes there and back are files of the draft release "farm". What the scripts said is in downloads/farm/<batch>/. Everyone can read what goes up, so this stops when
it holds a personal folder's name. Only free things are used: standard runners, in a public repository. This stops if that changes.
"""
import glob
import hashlib
import json
import math
import os
import subprocess
import sys
import time
import zipfile
from importlib.metadata import version

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KEEP = os.path.join(ROOT, "downloads", "farm")
REPO, OWNER, DRAFT, FLOW = "BachNewton/space-game-assets", "BachNewton", "farm", "build.yml"
PARTS, LONG, SHORT = 20, 14, 6                                         # the most parts of a batch, and how many may run at once: 20 together are all that the free plan gives
LARGEST = 1.9e9                                                        # bytes; GitHub takes files below 2 GiB
LOOK = 30                                                              # seconds between two looks at a run
NEED = "numpy", "scipy", "pillow"


def there():
    """True on a runner."""
    return bool(os.environ.get("BLENDER_EXE"))


def gh(*a, ok=False):
    """One call to GitHub as the repository's owner, without switching the account that is signed in."""
    token = subprocess.run(["gh", "auth", "token", "--user", OWNER], capture_output=True, text=True, check=True).stdout.strip()
    for wait in (5, 20, 60, 0):
        r = subprocess.run(["gh", *a], capture_output=True, text=True, encoding="utf-8", env=dict(os.environ, GH_TOKEN=token))
        if r.returncode == 0 or ok or not wait:
            break
        time.sleep(wait)
    if r.returncode and not ok:
        raise SystemExit(f"FARM: gh {' '.join(a[:3])} failed: {r.stderr.strip()[-400:]}")
    return r.stdout if r.returncode == 0 else None


def ready():
    """Stops unless the repository is public, where standard runners are free. {file in the release: its size}"""
    if json.loads(gh("repo", "view", REPO, "--json", "visibility"))["visibility"] != "PUBLIC":
        raise SystemExit("FARM: the repository is not public, so its runners are not free. Nothing was sent.")
    seen = gh("release", "view", DRAFT, "--repo", REPO, "--json", "assets", ok=True)
    if seen is None:
        gh("release", "create", DRAFT, "--repo", REPO, "--draft", "--title", "Work in progress", "--notes", "_🤖 Written by Claude for Kyle_\n\nFiles on their way to and from tools/farm.py.")
        seen = gh("release", "view", DRAFT, "--repo", REPO, "--json", "assets")
    return {a["name"]: a["size"] for a in json.loads(seen)["assets"]}


def clean(name, data):
    """Stops if something that goes up names the person at this computer, in any way that a path or a text would."""
    me = os.path.basename(os.path.expanduser("~")).lower().encode()
    low = data.lower()
    for a in (b"users/", b"users\\", b"users\\\\", b"home/", b"/c/users/"):
        if a + me in low:
            raise SystemExit(f"FARM: {name} holds the path of a personal folder. Nothing was sent.")
    return data


MINUTES = {"lighter": 120}                                            # after which a job is stopped because it must be hanging, by the name of its batch. No measure of anything
OTHERS = 45                                                            # the same for every other kind
HUNG = 124                                                             # see farm_run.py


def place(path):
    """Where a file goes in the bundle: what lies in the repo keeps its place there."""
    r = os.path.relpath(os.path.abspath(path), ROOT).replace("\\", "/")
    return f"elsewhere/{hashlib.md5(os.path.abspath(path).encode()).hexdigest()[:8]}/{os.path.basename(path)}" if r.startswith("..") or ":" in r else r


def digest(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def read(x):
    return x if isinstance(x, bytes) else open(x, "rb").read()


def pack(batch, jobs, folder, minutes):
    """Writes the bundles, each with about the same work. Returns how many."""
    size = lambda x: len(x) if isinstance(x, bytes) else os.path.getsize(x)
    cost = [j.get("cost") or sum(map(size, j.get("files", {}).values())) + 1 for j in jobs]
    n = min(PARTS, len(jobs))
    parts, load = [[] for _ in range(n)], [0] * n
    for i in sorted(range(len(jobs)), key=lambda i: -cost[i]):
        k = load.index(min(load))
        parts[k].append(i)
        load[k] += cost[i]
    scripts = {os.path.relpath(f, ROOT).replace("\\", "/"): f for p in ("*.py", "*.json", "*.npz", "showcase/*.py") for f in glob.glob(os.path.join(HERE, p))}
    for k, mine in enumerate(parts):
        files = dict(scripts)
        for i in mine:
            for name, x in jobs[i].get("files", {}).items():
                if name.startswith(("/", "..")) or ":" in name or "\\" in name:
                    raise SystemExit(f"FARM: {name} must be a path inside the bundle, with forward slashes")
                files[name] = x
        work = [dict(number=i, minutes=minutes, script=jobs[i]["script"], args=[str(a) for a in jobs[i].get("args", [])], blender=bool(jobs[i].get("blender")), out=list(jobs[i]["out"]), below=list(jobs[i].get("below", {}))) for i in mine]
        files["batch.json"] = json.dumps(work).encode()
        files["requirements.txt"] = "".join(f"{p}=={version(p)}\n" for p in NEED).encode()
        to = os.path.join(folder, f"{batch}.in.{k}.zip")
        with zipfile.ZipFile(to, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for name, x in files.items():
                z.writestr(name, clean(name, read(x)))
        if os.path.getsize(to) > LARGEST:
            raise SystemExit(f"FARM: a part has {os.path.getsize(to) / 1e9:.1f} GB, and GitHub takes 2 at most. Send fewer jobs at once.")
    return n, max(map(len, parts))


def runs(ok=False):
    """Our batches on GitHub, the newest first. ok: [] when GitHub doesn't answer."""
    return json.loads(gh("run", "list", "--repo", REPO, "--workflow", FLOW, "--limit", "100", "--json", "databaseId,displayTitle,status", ok=ok) or "[]")


def line(all_, batch):
    """What holds the computers while this batch waits, in words."""
    short = lambda r: r["displayTitle"].removeprefix("Build ")          # noqa: E731
    busy = []
    for r in all_:
        if r["status"] == "in_progress" and short(r) != batch:
            jobs = json.loads(gh("run", "view", str(r["databaseId"]), "--repo", REPO, "--json", "jobs", ok=True) or '{"jobs": []}')["jobs"]
            busy.append(f"{short(r)} ({sum(j['status'] == 'in_progress' for j in jobs)} computers, {sum(j['status'] == 'completed' for j in jobs)} of {len(jobs)} parts done)")
    queue = [short(r) for r in all_ if r["status"] not in ("completed", "in_progress")][::-1]
    before = queue.index(batch) if batch in queue else len(queue)
    return f"FARM {batch} waits. Running: {', '.join(busy) or 'nothing'}. Before it in the line: {', '.join(queue[:before]) or 'nothing'}"


def send(name, jobs, long=False):
    """Packs, uploads and starts a batch. Returns its name."""
    while True:
        batch = f"{'long-' * long}{name}-{time.strftime('%m%d-%H%M%S')}"
        folder = os.path.join(KEEP, batch)
        try:
            os.makedirs(folder)
            break
        except FileExistsError:                                        # another batch began in this second
            time.sleep(1)
    ready()
    limit = MINUTES.get(name, OTHERS)
    n, most = pack(batch, jobs, folder, limit)
    ins = [os.path.join(folder, f"{batch}.in.{k}.zip") for k in range(n)]
    note = dict(parts=n, below={str(i): {k: os.path.abspath(v) for k, v in j.get("below", {}).items()} for i, j in enumerate(jobs)}, out={str(i): {k: os.path.abspath(v) for k, v in j["out"].items()} for i, j in enumerate(jobs)}, fine={str(i): j.get("fine", [0]) for i, j in enumerate(jobs)},
                was={os.path.abspath(v): digest(v) for j in jobs for k, v in j.get("files", {}).items() if k in j["out"] and not isinstance(v, bytes)}, sent=sum(map(os.path.getsize, ins)))
    json.dump(note, open(os.path.join(folder, "batch.json"), "w"), indent=1)
    gh("release", "upload", DRAFT, *ins, "--repo", REPO, "--clobber")
    told = False
    while long and (ahead := [r["displayTitle"][6:] for r in runs() if r["status"] != "completed" and r["displayTitle"].startswith("Build long-")]):
        if not told:
            print(f"FARM {batch} waits until the long batch before it is done: {', '.join(ahead)}", flush=True)
            told = True
        time.sleep(LOOK)
    start = ["workflow", "run", FLOW, "--repo", REPO, "--ref", "main", "-f", f"batch={batch}", "-f", f"parts={json.dumps(list(range(n)))}"]
    more = ["-f", f"minutes={min(350, limit * math.ceil(most / 4) + 20)}"]
    slots = ["-f", f"at_once={LONG if long else SHORT}"]
    if gh(*start, *slots, *more, ok=True) is None:
        gh(*start, *slots)
    print(f"FARM {batch}: {len(jobs)} jobs in {n} parts, {note['sent'] / 1e6:.1f} MB sent", flush=True)
    return batch


def fetch(batch, check=None, said=None):
    """Waits for a batch, checks its results and puts them in place. {number of the job: what went wrong}. check(number, {path there: file}) may return what is wrong with a job's files."""
    folder = os.path.join(KEEP, batch)
    note = json.load(open(os.path.join(folder, "batch.json")))
    missed, seen = 0, None
    while True:                                                        # as long as it stands in the line, however long the line is
        all_ = runs(ok=True)
        run = next((r for r in all_ if r["displayTitle"] == f"Build {batch}"), None)
        missed = 0 if run or not all_ else missed + 1
        if run and run["status"] == "completed":
            break
        if missed > 20:
            raise SystemExit(f"FARM: GitHub knows no run for {batch}. Its files are still in the draft release.")
        now = run and run["status"] != "in_progress" and sorted(r["displayTitle"] for r in all_ if r["status"] == "in_progress")
        if now and now != seen:
            print(line(all_, batch), flush=True)
            seen = now
        time.sleep(LOOK)
    have, bad, got = ready(), {}, {}
    for k in range(note["parts"]):
        name = f"{batch}.out.{k}.zip"
        if name not in have:
            continue
        gh("release", "download", DRAFT, "--repo", REPO, "--pattern", name, "--dir", folder, "--clobber")
        with zipfile.ZipFile(os.path.join(folder, name)) as z:
            for r in json.loads(z.read("results.json")):
                i = str(r["number"])
                got[i] = r
                text = z.read(f"said/{i}.txt")
                open(os.path.join(folder, f"{i}.txt"), "wb").write(text)
                if said is not None:
                    said[int(i)], said[int(i), "code"] = text.decode("utf-8", "replace"), r["code"]
                for path in r["files"]:                                # what it wrote into a folder goes into the same folder here
                    base = max((b for b in note.get("below", {}).get(i, {}) if path.startswith(b + "/")), key=len, default=None)
                    if path not in note["out"][i] and base:
                        note["out"][i][path] = os.path.join(note["below"][i][base], path[len(base) + 1:])
                if r["code"] == HUNG:
                    bad[int(i)] = f"stopped, because it took longer than a job of its kind ever should. See downloads/farm/{batch}/{i}.txt"
                    continue
                if r["code"] not in note["fine"][i] or set(r["files"]) != set(note["out"][i]):
                    bad[int(i)] = f"ended with {r['code']}, {len(r['files'])} of {len(note['out'][i])} files. See downloads/farm/{batch}/{i}.txt"
                    continue
                new = {}
                for path, sha in r["files"].items():
                    data = z.read("files/" + path)
                    if hashlib.sha256(data).hexdigest() != sha:
                        bad[int(i)] = f"{path} came back damaged"
                        break
                    to = os.path.join(folder, "new", i, path)
                    os.makedirs(os.path.dirname(to), exist_ok=True)
                    open(to, "wb").write(data)
                    new[path] = to
                if any(digest(v) != note["was"][v] for v in map(note["out"][i].get, new) if v in note["was"]):
                    bad[int(i)] = "the file changed here in the meantime, so it was not replaced"
                wrong = bad.get(int(i)) or check and check(int(i), new)
                if wrong:
                    bad[int(i)] = wrong
                    continue
                for path, f in new.items():
                    os.makedirs(os.path.dirname(note["out"][i][path]), exist_ok=True)
                    os.replace(f, note["out"][i][path])
    for i in set(note["out"]) - set(got):
        bad[int(i)] = "never came back"
    back = sum(have.get(f"{batch}.out.{k}.zip", 0) for k in range(note["parts"]))
    print(f"FARM {batch}: {len(note['out']) - len(bad)} of {len(note['out'])} jobs good, {back / 1e6:.1f} MB came back", flush=True)
    for k in range(note["parts"]):                                     # only what this batch put there itself, and only parts that are safely here
        if f"{batch}.out.{k}.zip" in have:
            for name in (f"{batch}.in.{k}.zip", f"{batch}.out.{k}.zip"):
                if name in have:
                    gh("release", "delete-asset", DRAFT, name, "--repo", REPO, "--yes")
                if name.find(".in.") > 0 and os.path.exists(os.path.join(folder, name)):
                    os.remove(os.path.join(folder, name))
    note["done"] = len(got) == len(note["out"])
    json.dump(note, open(os.path.join(folder, "batch.json"), "w"), indent=1)
    return bad


def run(name, jobs, check=None, said=None, long=False):
    return fetch(send(name, jobs, long), check, said) if jobs else {}


def command(script, args, blender=True, also=(), each=False):
    """Runs one of our scripts there with the arguments that it would get here, says what it said and returns its exit code.
    Arguments that are files go along; folders too, and what it writes into them comes back. Two lines in the script itself can say more:
        # farm below: *.npz *.json        only these files of a folder are needed
        # farm also: floor-plans/*.json   these files of the repo are needed too
    also: more files. each: one job for each .glb among the arguments, when they are checked one by one."""
    import re
    text = open(os.path.join(ROOT, script), encoding="utf-8").read()
    line = lambda what: next((x.split() for x in re.findall(rf"^# farm {what}: (.*)$", text, re.M)), None)          # noqa: E731
    files, below, new = {place(f): os.path.abspath(f) for f in also}, {}, []
    for pattern in line("also") or ():
        files.update({place(f): f for f in glob.glob(os.path.join(ROOT, pattern))})
    for a in map(str, args):
        key, _, path = a.rpartition("=") if not os.path.exists(a) else ("", "", a)
        if os.path.isfile(path):
            files[place(path)] = os.path.abspath(path)
        elif path and os.path.isdir(path):
            below[place(path)] = os.path.abspath(path)
            for pattern in line("below") or ["**/*"]:
                files.update({place(f): f for f in glob.glob(os.path.join(path, pattern), recursive=True) if os.path.isfile(f) and not re.search(r"_LOD\d\.glb$", f)})
        else:
            new.append(a)
            continue
        new.append((key + "=" if key else "") + place(path))
    script = script.replace("\\", "/")
    job = dict(script=script, args=new, blender=blender, files=files, out={}, below=below, fine=list(range(256)))
    jobs = [job]
    models = [a for a in new if a.endswith(".glb") and a in files]
    if each and len(models) > 1:
        rest = [a for a in new if a not in models]
        jobs = [dict(job, args=[*rest, m], files={k: v for k, v in files.items() if k not in models or k == m}) for m in models]
    said = {}
    bad = run(os.path.basename(script)[:-3].replace("_", "-"), jobs, said=said)
    for i in range(len(jobs)):
        print(said.get(i, "").rstrip(), flush=True)
    for i, what in bad.items():
        print("FARM FAILED", jobs[i]["args"], what)
    return 1 if bad else max(said[i, "code"] for i in range(len(jobs)))


if __name__ == "__main__":
    if "--fetch" in sys.argv:
        batch = sys.argv[sys.argv.index("--fetch") + 1]
        wrong = fetch(batch)
        for i, out in json.load(open(os.path.join(KEEP, batch, "batch.json")))["out"].items():       # lighter versions: what was found goes into the one report
            f = out.get("downloads/lod/report.json")
            if f and int(i) not in wrong and os.path.exists(f):
                import lod
                new = json.load(open(f, encoding="utf-8"))
                lod.add_to_report(None, new)
                for name, x in new.items():
                    print("FAIL" if x["fails"] else "OK  ", name, "; ".join(x["fails"]))
        for i, what in wrong.items():
            print("FAIL", i, what)
        sys.exit(1 if wrong else 0)
    if len(sys.argv) > 1:
        sys.exit(__doc__)
    for f in sorted(glob.glob(os.path.join(KEEP, "*", "batch.json"))):
        x = json.load(open(f))
        if not x.get("done"):
            print(os.path.basename(os.path.dirname(f)), f"{len(x['out'])} jobs, {x['sent'] / 1e6:.1f} MB")
