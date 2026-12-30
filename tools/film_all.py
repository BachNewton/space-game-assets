"""python film_all.py [kinds] [sets] : films ships, craft, stations and home worlds into each set's video/ folder, two at a time. Skips films newer than their model."""
import os, sys, json, subprocess
from concurrent.futures import ThreadPoolExecutor
F = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = {"common-resolve": ("common_resolve", "good_errand", "open_door"), "open-horizon": ("open_horizon", "day_trip", "common_harbor"), "still-reckoning": ("still_reckoning", "small_proof", "long_proof"),
     "unspoken-answer": ("unspoken_answer", "sealed_note", "quiet_address"), "oathkeepers-anvil": ("oathkeepers_anvil", "first_spark", "common_hearth"), "borrowed-fortune": ("borrowed_fortune", "loose_change", "finders_wharf"),
     "compound-interest": ("compound_interest", "petty_cash", "fair_exchange"), "long-winter": ("long_winter", "short_thaw", "near_shelter"), "standing-order": ("standing_order", "second_notice", "central_registry"),
     "lamp-unbroken": ("lamp_unbroken", "carried_ember", "returning_place"), "second-memory": ("second_memory", "margin_note", "open_stacks"), "foregone-conclusion": ("foregone_conclusion", "settled_matter", "ample_provision"),
     "unanimous": ("unanimous", "every_courtesy", "the_threshold"), "civilian-ships": ("every_half_hour", "kitchen_table", "nearest_hand", "slow_and_certain", "stubborn_ounce", "the_scenic_route")}
kinds = sys.argv[1].split(",") if len(sys.argv) > 1 else ["ship", "world"]
sets = sys.argv[2].split(",") if len(sys.argv) > 2 else list(S)
jobs = []
for s in sets:
    d = os.path.normpath(os.path.join(F, s))
    if "ship" in kinds:
        jobs += [("ship", f"{d}/{n}.glb", f"{d}/video/{n}.mp4") for n in S[s]]
    if "world" in kinds and os.path.exists(f"{d}/home-system/system_data.json"):
        t = json.load(open(f"{d}/home-system/system_data.json", encoding="utf-8"))
        def walk(l):
            for p in l:
                yield p
                yield from walk(p.get("moons") or [])
        home = t["home"] if isinstance(t["home"], str) else t["home"].get("name")
        p = next(p for p in walk(t["planets"]) if p["name"] == home)
        jobs.append(("world", f"{d}/home-system/{p['model']}", f"{d}/video/home_world.mp4"))
        jobs.append(("orbit", f"{d}/home-system/{p['model']}", f"{d}/video/low_orbit.mp4"))


def go(j):
    kind, src, out = j
    if os.path.exists(out) and os.path.getmtime(out) > os.path.getmtime(src):
        return
    how = ["orbit_film.py", os.path.dirname(os.path.dirname(src)), out] if kind == "orbit" else ["showcase_video.py", kind, src, out]
    r = subprocess.run([sys.executable, os.path.join(F, "tools", "run_blender.py"), os.path.join(F, "tools", how[0]), *how[1:]], capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok = "VIDEO OK" in r.stdout
    print("FILMED" if ok else "PROBLEM", out[-60:], "" if ok else (r.stdout + r.stderr)[-500:], flush=True)


print(len(jobs), "films", flush=True)
with ThreadPoolExecutor(2) as ex:
    list(ex.map(go, jobs))
print("ALL DONE")
