"""Hands work to GitHub's free runners or to the other computer of ours, and puts the results in place here.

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
    card     True for what needs a graphics card. Only the other computer has one
    threads  how many processors it can use at most. Without it, its share of them
    env      {name: text} that the script finds in its environment
    cost     how much work it is against the others, such as its triangles. Without it, the size of its files

Where it goes: to the other computer when tools/slots/remote names one (the name that ssh knows it by; never in Git) and it has room, because work starts there at once. Otherwise to GitHub.
Long batches go to GitHub, and the other computer takes a share when it is free. --farm among the arguments means GitHub, --there the other computer, --here neither.
Files that it already has are not sent again: farm_there.py keeps them there by their checksums.

On GitHub the work is .github/workflows/build.yml, and farm_run.py does it there: 4 jobs at once on each of up to PARTS computers, with the same Blender as here and no graphics card.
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
BESIDE = 4e8                                                           # bytes that may lie beside a file outside the repo when it goes along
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
    if (name_ := host()) and name_.lower().encode() in low:
        raise SystemExit(f"FARM: {name} names our other computer. Nothing was sent.")
    for a in (b"users/", b"users\\", b"users\\\\", b"home/", b"/c/users/"):
        if a + me in low:
            raise SystemExit(f"FARM: {name} holds the path of a personal folder. Nothing was sent.")
    return data


MINUTES = {"lighter": 120}                                            # after which a job is stopped because it must be hanging, by the name of its batch. No measure of anything
OTHERS = 45                                                            # the same for every other kind
BROKE = 70                                                             # see run_blender.py
HUNG = 124                                                             # see farm_run.py


def place(path):
    """Where a file goes in the bundle: what lies in the repo keeps its place there."""
    r = os.path.relpath(os.path.abspath(path), ROOT).replace("\\", "/")
    return f"elsewhere/{hashlib.md5(os.path.abspath(path).encode()).hexdigest()[:8]}/{os.path.basename(path)}" if r.startswith("..") or ":" in r else r


def digest(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def read(x):
    return x if isinstance(x, bytes) else open(x, "rb").read()


def bundle(jobs, mine, minutes, long=False):
    """{path: file here, or bytes} of everything that these jobs need."""
    files = {os.path.relpath(f, ROOT).replace("\\", "/"): f for p in ("*.py", "*.json", "*.npz", "showcase/*.py") for f in glob.glob(os.path.join(HERE, p))}
    for i in mine:
        for name, x in jobs[i].get("files", {}).items():
            if name.startswith(("/", "..")) or ":" in name or "\\" in name:
                raise SystemExit(f"FARM: {name} must be a path inside the bundle, with forward slashes")
            files[name] = x
    files["batch.json"] = json.dumps([dict(number=i, minutes=minutes, script=jobs[i]["script"], args=[str(a) for a in jobs[i].get("args", [])], blender=bool(jobs[i].get("blender")), out=list(jobs[i]["out"]),
                                           below=list(jobs[i].get("below", {})), card=bool(jobs[i].get("card")), threads=jobs[i].get("threads"), env=jobs[i].get("env", {}), long=long) for i in mine]).encode()
    files["requirements.txt"] = "".join(f"{p}=={version(p)}\n" for p in NEED).encode()
    return files


def pack(batch, jobs, folder, minutes):
    """Writes the bundles for GitHub, each with about the same work. Returns how many, and the most jobs in one."""
    size = lambda x: len(x) if isinstance(x, bytes) else os.path.getsize(x)
    cost = [j.get("cost") or sum(map(size, j.get("files", {}).values())) + 1 for j in jobs]
    n = min(PARTS, len(jobs))
    parts, load = [[] for _ in range(n)], [0] * n
    for i in sorted(range(len(jobs)), key=lambda i: -cost[i]):
        k = load.index(min(load))
        parts[k].append(i)
        load[k] += cost[i]
    for k, mine in enumerate(parts):
        files = bundle(jobs, mine, minutes)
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


def host():
    """What ssh calls the other computer of ours, or None."""
    try:
        return open(os.path.join(HERE, "slots", "remote"), encoding="utf-8").read().split()[0]
    except (OSError, IndexError):
        return None


def renders():
    """True when pictures may go there by themselves: the second word in tools/slots/remote says so."""
    try:
        return "renders" in open(os.path.join(HERE, "slots", "remote"), encoding="utf-8").read().split()[1:]
    except OSError:
        return False


def tell(what, *a, send=None, to=None):
    """One call of farm_there.py on the other computer: what it answers, or None when it doesn't answer. send: bytes, or a function that writes them into an open pipe."""
    global COPIED
    script = open(os.path.join(HERE, "farm_there.py"), "rb").read().replace(b"\r\n", b"\n")
    there_ = f"farm/farm_there_{hashlib.sha256(script).hexdigest()[:8]}.py"
    base = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=8", host()]
    if not COPIED:
        r = subprocess.run([*base, f"test -e {there_} || {{ cat > {there_}.$$ && mv {there_}.$$ {there_}; }}"], input=script, capture_output=True)
        if r.returncode:
            return None
        COPIED = True
    p = subprocess.Popen([*base, " ".join(["farm/python/bin/python", there_, what, *a])], stdin=subprocess.PIPE, stdout=to or subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        if callable(send):
            send(p.stdin)
            send = None
        out, err = p.communicate(send)
    except OSError:                                                    # the line broke, or the script there ended early
        p.kill()
        if (why := p.stderr.read().decode("utf-8", "replace").strip()):
            print(f"FARM: the other computer stopped at '{what}': {why[-200:]}", flush=True)
        return None
    if p.returncode == 255:
        return None
    if p.returncode:
        raise SystemExit(f"FARM: the other computer could not do '{what}': {err.decode('utf-8', 'replace')[-400:]}")
    return out if to is None else b"good"


COPIED, LOOKED = False, None


def look():
    """How busy the other computer is, or None when there is none or it doesn't answer. Asked once in a run."""
    global LOOKED
    if LOOKED is None:
        said = tell("look") if host() and not there() else None
        if host() and not there() and said is None:
            print("FARM: the other computer doesn't answer, so the work goes where it goes without it", flush=True)
        LOOKED = json.loads(said) if said else False
    return LOOKED or None


def send_there(batch, jobs, long):
    """Starts a batch on the other computer. {path here: checksum} of what was sent, and the bytes that had to travel, or None when it doesn't answer."""
    import io
    import tarfile
    files = bundle(jobs, range(len(jobs)), MINUTES.get(batch.removeprefix("long-").rsplit("-", 2)[0], OTHERS), long)
    sums = {n: hashlib.sha256(x).hexdigest() if isinstance(x, bytes) else digest(x) for n, x in files.items()}
    of, sent = {s: files[n] for n, s in sums.items()}, 0
    missing = tell("need", send=json.dumps(list(of)).encode())
    if missing is None:
        return None
    missing = json.loads(missing)

    moved = {}

    def give(lot):
        def into(pipe):
            with tarfile.open(fileobj=pipe, mode="w|gz", compresslevel=1) as t:
                for s in lot:
                    data = read(of[s])
                    x = tarfile.TarInfo(hashlib.sha256(data).hexdigest())
                    moved[s] = x.name                                  # another one than before when somebody changed the file in between
                    x.size = len(data)
                    t.addfile(x, io.BytesIO(data))
            pipe.close()
        return into
    if missing:
        size = {s: len(of[s]) if isinstance(of[s], bytes) else os.path.getsize(of[s]) for s in missing}
        sent, lots = sum(size.values()), [[]]
        if sent > 5e7:
            print(f"FARM {batch}: {len(missing)} of {len(of)} files have to go to the other computer first, {sent / 1e6:.0f} MB. They stay there for the next time", flush=True)
        for s in missing:                                              # in pieces, so that a line that breaks costs little
            if sum(size[x] for x in lots[-1]) > 6e7:
                lots.append([])
            lots[-1].append(s)
        for lot in lots:
            for wait in (5, 30, 90, None):
                if tell("put", send=give(lot)) is not None:
                    break
                if wait is None:
                    return None
                time.sleep(wait)
        sums = {n: moved.get(s, s) for n, s in sums.items()}
    if tell("start", batch, send=json.dumps(sums).encode()) is None and tell("state", batch) is None:
        return None
    return {os.path.abspath(files[n]): s for n, s in sums.items() if not isinstance(files[n], bytes)}, sent


def place_for(jobs, long):
    """there, github, or both for a long batch while the other computer is free."""
    if "--there" in sys.argv or any(j.get("card") for j in jobs):
        if not look():
            raise SystemExit("FARM: this work needs the other computer, and it doesn't answer")
        return "there"
    if "--farm" in sys.argv or not look():
        return "github"
    if long:
        return "github" if look()["running"] or len(jobs) < 20 else "both"
    return "github" if look()["line"] else "there"


def send(name, jobs, long=False, place="github"):
    """Packs, uploads and starts a batch. Returns its name."""
    while True:
        batch = f"{'long-' * long}{name}-{time.strftime('%m%d-%H%M%S')}"
        folder = os.path.join(KEEP, batch)
        try:
            os.makedirs(folder)
            break
        except FileExistsError:                                        # another batch began in this second
            time.sleep(1)
    if place == "there":
        done = send_there(batch, jobs, long)
        if done is None and ("--there" in sys.argv or any(j.get("card") for j in jobs)):
            raise SystemExit("FARM: the other computer stopped answering before the work began")
        if done:
            sums, sent = done
            outs = {os.path.abspath(v) for j in jobs for v in j["out"].values()}
            roots = tuple(os.path.abspath(v) + os.sep for j in jobs for v in j.get("below", {}).values())
            note = note_of(jobs, 1, sent, {f: s for f, s in sums.items() if f in outs or roots and f.startswith(roots)}, "there")
            json.dump(note, open(os.path.join(folder, "batch.json"), "w"), indent=1)
            print(f"FARM {batch}: {len(jobs)} jobs to the other computer, {sent / 1e6:.1f} MB that it did not have", flush=True)
            return batch
        print("FARM: the other computer stopped answering, so this goes to GitHub", flush=True)
    ready()
    limit = MINUTES.get(name, OTHERS)
    n, most = pack(batch, jobs, folder, limit)
    ins = [os.path.join(folder, f"{batch}.in.{k}.zip") for k in range(n)]
    was = {os.path.abspath(v): digest(v) for j in jobs for k, v in j.get("files", {}).items() if not isinstance(v, bytes) and (k in j["out"] or any(k.startswith(b + "/") for b in j.get("below", {})))}
    note = note_of(jobs, n, sum(map(os.path.getsize, ins)), was, "github")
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


def note_of(jobs, parts, sent, was, where):
    """What fetch() has to know about a batch. was: {file here: its checksum when it was sent}, for all that may be replaced."""
    full = lambda d: {k: os.path.abspath(v) for k, v in d.items()}      # noqa: E731
    return dict(place=where, parts=parts, sent=sent, was=was, below={str(i): full(j.get("below", {})) for i, j in enumerate(jobs)}, out={str(i): full(j["out"]) for i, j in enumerate(jobs)},
                fine={str(i): j.get("fine", [0]) for i, j in enumerate(jobs)}, pictures=[str(i) for i, j in enumerate(jobs) if j.get("card")])


def wait_there(batch, folder):
    """Waits until the other computer is done with a batch and gets the results. The work goes on there when the line breaks, so this waits for the line too."""
    silent = False
    while True:
        said = tell("state", batch)
        if (said is None) != silent:
            silent = said is None
            print(f"FARM {batch}: " + ("the other computer doesn't answer. The work goes on there; waiting for it" if silent else "the other computer answers again"), flush=True)
        now = json.loads(said)["state"] if said else None
        if now == "done":
            part = os.path.join(folder, "coming.zip")
            with open(part, "wb") as f:
                got = tell("get", batch, to=f)
            if got and zipfile.is_zipfile(part):
                os.replace(part, os.path.join(folder, f"{batch}.out.0.zip"))
                return
        elif now in ("lost", "unknown"):
            if os.path.exists(os.path.join(folder, f"{batch}.out.0.zip")):
                return
            raise SystemExit(f"FARM: {batch} is {now} on the other computer. Start it again.")
        time.sleep(3)


def fetch(batch, check=None, said=None):
    """Waits for a batch, checks its results and puts them in place. {number of the job: what went wrong}. check(number, {path there: file}) may return what is wrong with a job's files."""
    folder = os.path.join(KEEP, batch)
    note = json.load(open(os.path.join(folder, "batch.json")))
    here = note.get("place") == "there"
    if here:
        wait_there(batch, folder)
    missed, seen = 0, None
    while not here:                                                    # as long as it stands in the line, however long the line is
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
    have, bad, got = {} if here else ready(), {}, {}
    for k in range(note["parts"]):
        name = f"{batch}.out.{k}.zip"
        if name in have:
            gh("release", "download", DRAFT, "--repo", REPO, "--pattern", name, "--dir", folder, "--clobber")
        elif not os.path.exists(os.path.join(folder, name)):           # fetched before, by a call that was ended
            continue
        with zipfile.ZipFile(os.path.join(folder, name)) as z:
            for r in json.loads(z.read("results.json")):
                i = str(r["number"])
                got[i] = r
                text = z.read(f"said/{i}.txt")
                open(os.path.join(folder, f"{i}.txt"), "wb").write(text)
                if said is not None:
                    said[int(i)], said[int(i), "code"] = text.decode("utf-8", "replace"), r["code"]
                for path in r["files"]:                                # what it wrote into a folder goes into the same folder here
                    base = max((b for b in note.get("below", {}).get(i, {}) if path.startswith(b)), key=len, default=None)
                    if path not in note["out"][i] and base:
                        note["out"][i][path] = os.path.normpath(note["below"][i][base] + path[len(base):])
                if r["code"] == BROKE:
                    bad[int(i)] = f"its script could not be opened, or threw an error. See downloads/farm/{batch}/{i}.txt"
                    continue
                if r["code"] == HUNG:
                    bad[int(i)] = f"stopped, because it took longer than a job of its kind ever should. See downloads/farm/{batch}/{i}.txt"
                    continue
                if r["code"] not in note["fine"][i] or set(r["files"]) != set(note["out"][i]):
                    bad[int(i)] = f"ended with {r['code']}, {len(r['files'])} of {len(note['out'][i])} files. See downloads/farm/{batch}/{i}.txt"
                    continue
                if i in note.get("pictures", ()) and not r["files"]:
                    bad[int(i)] = f"it makes pictures, but none came back. See downloads/farm/{batch}/{i}.txt"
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
                if any(not os.path.exists(v) or digest(v) != note["was"][v] for v in map(note["out"][i].get, new) if v in note["was"]):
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
    back = sum(os.path.getsize(z) for z in glob.glob(os.path.join(folder, "*.out.*.zip")))
    if here and len(got) == len(note["out"]):
        tell("drop", batch)
    print(f"FARM {batch}: {len(note['out']) - len(bad)} of {len(note['out'])} jobs good, {back / 1e6:.1f} MB came back", flush=True)
    for k in range(note["parts"]):                                     # only what this batch put there itself, and only parts that are safely here
        if f"{batch}.out.{k}.zip" in have:
            for name in (f"{batch}.in.{k}.zip", f"{batch}.out.{k}.zip"):
                if name in have:
                    gh("release", "delete-asset", DRAFT, name, "--repo", REPO, "--yes", ok=True)
                if name.find(".in.") > 0 and os.path.exists(os.path.join(folder, name)):
                    os.remove(os.path.join(folder, name))
    note["done"] = len(got) == len(note["out"])
    json.dump(note, open(os.path.join(folder, "batch.json"), "w"), indent=1)
    return bad


def run(name, jobs, check=None, said=None, long=False):
    """Everything in one call; see the top of this file."""
    if not jobs:
        return {}
    where = place_for(jobs, long)
    if where != "both":
        return fetch(send(name, jobs, long, where), check, said)
    from concurrent.futures import ThreadPoolExecutor
    lots = {"there": list(range(0, len(jobs), 8)), "github": [i for i in range(len(jobs)) if i % 8]}                # it works at 7 at once in a long batch, GitHub at 56
    bad = {}

    def part(where):
        mine, heard = lots[where], {}
        b = fetch(send(name, [jobs[i] for i in mine], long, where), check and (lambda i, new: check(mine[i], new)), heard)
        return {mine[i]: x for i, x in b.items()}, {(mine[k[0]], k[1]) if isinstance(k, tuple) else mine[k]: x for k, x in heard.items()}
    with ThreadPoolExecutor(2) as ex:
        for b, heard in ex.map(part, lots):
            bad.update(b)
            if said is not None:
                said.update(heard)
    return bad


def needs(script):
    """The files of the repo that a script of ours may open: its own folder, and every folder that it or a module it loads names. And whether it can run on another computer at all:
    not when one of them names a drive or a font of Windows."""
    import re
    top = [d for d in os.listdir(ROOT) if os.path.isdir(os.path.join(ROOT, d)) and d not in ("downloads", "tools") and not d.startswith(".")]
    script = os.path.abspath(os.path.join(ROOT, script))
    todo, seen, folders, free = [script], set(), {place(script).split("/")[0]} & set(top), True
    while todo:
        f = todo.pop()
        if f in seen or not os.path.exists(f):
            continue
        seen.add(f)
        text = open(f, encoding="utf-8", errors="replace").read()
        if os.path.dirname(f) != HERE:
            free = free and not re.search(r"""\b[A-Z]:[/\\]|truetype\(["'][\w-]+\.ttf|bahnschrift|segoe""", text)
        folders |= {d for d in top if re.search(rf"""["'/]{re.escape(d)}["'/]""", text)}
        for names in re.findall(r"^\s*(?:from|import) +([\w, ]+)", text, re.M):
            todo += [os.path.join(d, n.split()[0] + ".py") for n in names.split(",") if n.split() for d in (os.path.dirname(f), HERE)]
    out = {}
    for d in folders:
        for where, under, names in os.walk(os.path.join(ROOT, d)):
            under[:] = [u for u in under if u not in ("renders", "test-renders", "video", "__pycache__")]
            for n in names:
                if not re.search(r"_LOD\d\.glb$|\.(blend1?|mp4)$", n):
                    out[place(os.path.join(where, n))] = os.path.join(where, n)
    return out, {d: os.path.join(ROOT, d) for d in folders}, free


def settings(files):
    """What our scripts read from the environment and somebody has set here: {name: text}."""
    import re
    names = set()
    for n, f in files.items():
        if n.endswith(".py"):
            names |= set(re.findall(r"""environ(?:\.get\(|\[)["'](\w+)["']""", open(f, encoding="utf-8", errors="replace").read()))
    return {n: os.environ[n] for n in names - {"TEMP", "TMP", "PATH", "HOME", "LOCALAPPDATA", "APPDATA", "USERPROFILE", "BLENDER_EXE", "BLENDER_TURN"} if n in os.environ}


def command(script, args, blender=True, also=(), each=False, card=False, tree=False):
    """Runs one of our scripts there with the arguments that it would get here, says what it said and returns its exit code.
    Arguments that are files go along; folders too, and what it writes into them comes back. Two lines in the script itself can say more:
        # farm below: *.npz *.json        only these files of a folder are needed
        # farm also: floor-plans/*.json   these files of the repo are needed too
    also: more files. each: one job for each .glb among the arguments, when they are checked one by one.
    card: it makes pictures, so it goes to the other computer. tree: all that needs() finds goes along, and everything that the script writes into those folders comes back.
    The exit code is BROKE when the script could not run there at all."""
    import re
    real = os.path.abspath(os.path.join(ROOT, script))
    args, script = [a for a in args if a not in ("--there", "--farm")], place(real)
    text = open(real, encoding="utf-8").read()
    line = lambda what: next((x.split() for x in re.findall(rf"^# farm {what}: (.*)$", text, re.M)), None)          # noqa: E731
    files, below, new, env = {place(f): os.path.abspath(f) for f in also}, {}, [], {}
    if tree:
        own, below, _ = needs(real)
        files.update(own)
        for n, x in settings(own).items():
            if re.match(r"[A-Za-z]:[/\\]|/[a-z]/", x) or os.path.exists(x):       # a folder for results
                below[place(x)] = os.path.abspath(x)
                files.update({place(x) + "/" + os.path.relpath(f, x).replace("\\", "/"): f for f in glob.glob(os.path.join(x, "**", "*"), recursive=True) if os.path.isfile(f)})
                x = place(x)
            env[n] = x
    for pattern in line("also") or ():
        files.update({place(f): f for f in glob.glob(os.path.join(ROOT, pattern))})
    for a in map(str, args):
        key, _, path = a.rpartition("=") if not os.path.exists(a) else ("", "", a)
        home = os.path.dirname(os.path.abspath(path))
        if tree and path and place(path).startswith("elsewhere/") and os.path.isdir(home) and (os.path.isfile(path) or re.match(r"[A-Za-z]:[/\\]", path) and os.path.splitext(path)[1]):
            near = [f for f in glob.glob(os.path.join(home, "*")) if os.path.isfile(f)]                     # a file outside the repo, to read or to write: what lies beside it may be needed too
            if sum(map(os.path.getsize, near)) > BESIDE:
                raise SystemExit(f"FARM: too much lies beside {os.path.basename(path)} to send it along")
            below[place(home)] = home
            files.update({f"{place(home)}/{os.path.basename(f)}": f for f in near})
            new.append((key + "=" if key else "") + f"{place(home)}/{os.path.basename(path)}")
            continue
        if os.path.isfile(path):
            files[place(path)] = os.path.abspath(path)
        elif path and (os.path.isdir(path) or tree and re.match(r"[A-Za-z]:[/\\]", path) and not os.path.splitext(path)[1]):
            below[place(path)] = os.path.abspath(path)
            for pattern in line("below") or ["**/*"]:
                files.update({place(path) + "/" + os.path.relpath(f, path).replace("\\", "/"): f for f in glob.glob(os.path.join(path, pattern), recursive=True) if os.path.isfile(f) and not re.search(r"_LOD\d\.glb$", f)})
        else:
            new.append(a)
            continue
        new.append((key + "=" if key else "") + place(path))
    if script not in files and not script.startswith("tools/"):
        files[script] = real
    job = dict(script=script, args=new, blender=blender, files=files, out={}, below=below, env=env, card=card, fine=[c for c in range(128) if c not in (2, BROKE, HUNG)])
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
    if any((said.get((i, "code")) or BROKE) == BROKE for i in bad):
        return BROKE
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
            print(os.path.basename(os.path.dirname(f)), f"{len(x['out'])} jobs, {x['sent'] / 1e6:.1f} MB", "on the other computer" if x.get("place") == "there" else "on GitHub")
