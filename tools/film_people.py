"""python film_people.py [kinds] [sets] : films people into each set's video/ folder, two at a time. Skips films newer than their model.

walk   an away team from the people kit, walking      people_walk.mp4
talk   five of the crew in conversation               people_talk.mp4
moves  one crew member going through every clip       people_moves.mp4
"""
import glob, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
F = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# set: (kit folder, crew member, light)
S = {"common-resolve": ("people-kit", "crew/officer_moss.glb", 1.6), "open-horizon": ("people-kit", "marowen_crew.glb", 1.6), "still-reckoning": ("people-kit", "oshene_crew.glb", 1.6),
     "unspoken-answer": ("people-kit", "selvane_crew.glb", 1.15), "oathkeepers-anvil": ("people-kit", "brannoc_crew.glb", 1.6), "borrowed-fortune": ("people-kit", "pellin_crew.glb", 1.6),
     "compound-interest": ("people-kit", "ombrey_crew.glb", 1.5), "standing-order": ("people-kit", "stelk_crew.glb", .95), "second-memory": ("people-kit", "lorune_crew.glb", 1.5),
     "made-people": ("people-kit-likewise", "likewise_crew.glb", 1.5), "unanimous": ("people-kit/human", "joined_human_crew.glb", 1.3), "lamp-unbroken": ("people-kit", "amarit_crew.glb", 1.2),
     "long-winter": ("people-kit", "hallin_crew.glb", 1.5), "foregone-conclusion": ("people-kit", "kesh_crew.glb", 1.6)}
kinds = sys.argv[1].split(",") if len(sys.argv) > 1 else ["walk", "talk", "moves"]
sets = sys.argv[2].split(",") if len(sys.argv) > 2 else list(S)
jobs = []
for kind in kinds:
    for s in sets:
        d = os.path.normpath(os.path.join(F, s))
        kit, one, light = S[s]
        out = f"{d}/video/people_{kind}.mp4"
        os.makedirs(os.path.dirname(out), exist_ok=True)
        note = json.load(open(f"{d}/{one[:-4]}.movement.json"))
        note = note.get("clips", note)
        pace = (note["Walk"] if isinstance(note, dict) else next(c for c in note if c.get("name") == "Walk"))["speed_mps"]
        if kind == "moves":
            jobs.append((f"{d}/{one}", out, ["showcase_video.py", "person", f"{d}/{one}", out]))
        else:
            more = ["group=away_team", "count=6", "seed=2", "walk", f"pace={pace}"] if kind == "walk" else ["group=crew", "count=5", "chat", f"apart={1 if s == 'foregone-conclusion' else .8}", "clip=Idle,Talk"]        # Kesh are broad
            jobs.append((glob.glob(f"{d}/{kit}/*_kit.glb")[0], out, ["people_view.py", f"{d}/{kit}", out, f"light={light}", *more]))


def go(j):
    src, out, how = j
    if os.path.exists(out) and os.path.getmtime(out) > os.path.getmtime(src):
        return
    r = subprocess.run([sys.executable, os.path.join(F, "tools", "run_blender.py"), os.path.join(F, "tools", how[0]), *how[1:]], capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok = "VIDEO OK" in r.stdout
    print("FILMED" if ok else "PROBLEM", out[-60:], next((l for l in r.stdout.splitlines() if "[queue]" in l), "") if ok else (r.stdout + r.stderr)[-600:], flush=True)


print(len(jobs), "films", flush=True)
with ThreadPoolExecutor(2) as ex:
    list(ex.map(go, jobs))
print("ALL DONE")
